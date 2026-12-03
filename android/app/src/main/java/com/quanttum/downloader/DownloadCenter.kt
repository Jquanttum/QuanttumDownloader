package com.quanttum.downloader

import android.content.ContentValues
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Environment
import android.provider.MediaStore
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID

/**
 * Everything that downloads lives here: the queue, yt-dlp, saving to the Downloads folder.
 * The UI only watches [jobs] and calls the functions below.
 */
object DownloadCenter {
    private const val MAX_REFRESHES = 3
    private const val MAX_PLAYLIST = 200
    private const val WEEK = 7L * 24 * 3600 * 1000

    private lateinit var app: Context
    private lateinit var store: Store
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val starting = HashSet<String>()                      // launched, not yet RUNNING
    private val stopReason = HashMap<String, String>()            // id -> "pause" | "cancel"
    private val lastPush = HashMap<String, Long>()

    private val _jobs = MutableStateFlow<List<Item>>(emptyList())
    val jobs: StateFlow<List<Item>> = _jobs.asStateFlow()

    private val _engine = MutableStateFlow<Engine>(Engine.Loading)
    val engine: StateFlow<Engine> = _engine.asStateFlow()

    fun init(context: Context) {
        app = context.applicationContext
        Settings.init(app)
        store = Store(app)
        // Anything that was running when the app died is now paused; the partial file is still there.
        _jobs.value = store.load().map {
            if (it.active) it.copy(state = State.PAUSED, message = "Paused — tap Resume") else it
        }
        scope.launch {
            try {
                YoutubeDL.getInstance().init(app)
                FFmpeg.getInstance().init(app)
                _engine.value = Engine.Ready
            } catch (e: Exception) {
                _engine.value = Engine.Broken(Util.friendly(e.message ?: e.toString()))
                return@launch
            }
            autoUpdateIfDue()
        }
    }

    // ---------------------------------------------------------------- list helpers

    private fun get(id: String) = synchronized(this) { _jobs.value.firstOrNull { it.id == id } }

    private fun update(id: String, persist: Boolean = true, change: (Item) -> Item) {
        synchronized(this) { _jobs.value = _jobs.value.map { if (it.id == id) change(it) else it } }
        if (persist) store.save(_jobs.value)
    }

    private fun workDir(id: String): File =
        File(app.getExternalFilesDir(null) ?: app.filesDir, "work/$id")

    // ---------------------------------------------------------------- engine

    private suspend fun awaitEngine() {
        val e = _engine.first { it !is Engine.Loading }
        if (e is Engine.Broken) throw IllegalStateException(e.reason)
    }

    private fun looksLikePlaylist(url: String): Boolean {
        val u = url.lowercase()
        return "/playlist" in u || "/sets/" in u || "/album" in u || "/channel/" in u || "/@" in u ||
            "/videos" in u || ("list=" in u && "v=" !in u)
    }

    /** Looks a link up: one video (title, thumbnail, length) or a playlist of several. */
    suspend fun analyse(url: String): Found = withContext(Dispatchers.IO) {
        awaitEngine()
        if (looksLikePlaylist(url)) {
            val entries = playlistEntries(url)
            if (entries.size > 1) return@withContext Found.Playlist(url, entries)
        }
        val req = YoutubeDLRequest(url)
        req.addOption("--no-playlist")
        val info = YoutubeDL.getInstance().getInfo(req)
        Found.Single(
            Info(
                url = url,
                title = info.title?.takeIf { it.isNotBlank() } ?: "Video",
                thumbnail = info.thumbnail,
                uploader = info.uploader,
                seconds = info.duration,
            )
        )
    }

    private fun playlistEntries(url: String): List<Entry> {
        val req = YoutubeDLRequest(url)
        req.addOption("--flat-playlist")
        req.addOption("--no-warnings")
        req.addOption("--playlist-end", MAX_PLAYLIST.toString())
        req.addOption("--print", "%(title)s\t%(url)s")
        val out = YoutubeDL.getInstance().execute(req).out ?: return emptyList()
        return out.lineSequence().mapNotNull { line ->
            val parts = line.split('\t', limit = 2)
            val link = parts.getOrNull(1)?.trim().orEmpty()
            if (!link.startsWith("http")) null
            else Entry(link, parts[0].trim().takeIf { it.isNotEmpty() && it != "NA" } ?: link)
        }.toList()
    }

    /** Pulls the newest yt-dlp so sites that changed keep working. Returns a short message. */
    suspend fun updateEngine(): String = withContext(Dispatchers.IO) {
        awaitEngine()
        YoutubeDL.getInstance().updateYoutubeDL(app)
        Settings.lastUpdate = System.currentTimeMillis()
        YoutubeDL.getInstance().version(app)?.let { "yt-dlp is now at $it" } ?: "yt-dlp is up to date"
    }

    private fun autoUpdateIfDue() {
        if (!Settings.autoUpdate) return
        if (System.currentTimeMillis() - Settings.lastUpdate < WEEK) return
        runCatching {
            YoutubeDL.getInstance().updateYoutubeDL(app)
            Settings.lastUpdate = System.currentTimeMillis()
        }
    }

    fun engineVersion(): String? = runCatching { YoutubeDL.getInstance().version(app) }.getOrNull()

    // ---------------------------------------------------------------- user actions

    /** True when this link is already waiting, downloading, paused or finished. */
    fun isDuplicate(url: String) =
        _jobs.value.any { it.url == url && it.state != State.CANCELED && it.state != State.FAILED }

    /** Adds one download. Returns false if the same link is already in the list. */
    fun enqueue(url: String, title: String, thumbnail: String?, quality: Quality): Boolean {
        if (isDuplicate(url)) return false
        val item = Item(
            id = UUID.randomUUID().toString(), url = url, title = title,
            thumbnail = thumbnail, quality = quality, message = "Waiting…",
        )
        synchronized(this) { _jobs.value = listOf(item) + _jobs.value }
        store.save(_jobs.value)
        DownloadService.start(app)
        pump()
        return true
    }

    fun pause(id: String) {
        val item = get(id) ?: return
        if (!item.active) return
        synchronized(this) { stopReason[id] = "pause" }
        if (item.state == State.QUEUED) {
            update(id) { it.copy(state = State.PAUSED, message = "Paused") }
        } else {
            runCatching { YoutubeDL.getInstance().destroyProcessById(id) }
        }
    }

    fun resume(id: String) {
        val item = get(id) ?: return
        if (item.state != State.PAUSED && item.state != State.FAILED && item.state != State.CANCELED) return
        synchronized(this) { stopReason.remove(id) }
        update(id) { it.copy(state = State.QUEUED, message = "Waiting…") }
        DownloadService.start(app)
        pump()
    }

    fun cancel(id: String) {
        val item = get(id) ?: return
        synchronized(this) { stopReason[id] = "cancel" }
        if (item.state == State.RUNNING) {
            runCatching { YoutubeDL.getInstance().destroyProcessById(id) }
        } else if (item.active || item.state == State.PAUSED) {
            finishCanceled(id)
        }
    }

    /** Takes a row off the list. A finished file already in Downloads is left alone. */
    fun remove(id: String) {
        val item = get(id) ?: return
        if (item.state == State.RUNNING) return
        if (item.state != State.DONE) workDir(id).deleteRecursively()
        synchronized(this) { _jobs.value = _jobs.value.filterNot { it.id == id } }
        store.save(_jobs.value)
    }

    fun clearFinished() {
        _jobs.value.filter { it.state == State.DONE || it.state == State.CANCELED }.forEach { remove(it.id) }
    }

    private fun finishCanceled(id: String) {
        workDir(id).deleteRecursively()
        synchronized(this) { stopReason.remove(id) }
        update(id) { it.copy(state = State.CANCELED, message = "Canceled", progress = 0f) }
    }

    // ---------------------------------------------------------------- partial recovery

    private fun partialFiles(id: String): List<File> =
        workDir(id).listFiles()?.filter { it.isFile && it.length() > 0 && it.name.endsWith(".part") } ?: emptyList()

    fun hasPartial(id: String): Boolean {
        val s = get(id)?.state
        return (s == State.FAILED || s == State.PAUSED) && partialFiles(id).isNotEmpty()
    }

    /**
     * Copies what was downloaded so far into Downloads as "<name> (partial).<ext>".
     * Works best for single-file downloads; it may not play in every app. Returns a message.
     */
    suspend fun savePartial(id: String): String = withContext(Dispatchers.IO) {
        val part = partialFiles(id).maxByOrNull { it.length() } ?: return@withContext "Nothing was downloaded yet."
        try {
            val clean = part.name.removeSuffix(".part")
                .replace(Regex("""\.f[\w-]+(?=\.[^.]+$)"""), "")
            val dot = clean.lastIndexOf('.')
            val name = if (dot > 0) clean.substring(0, dot) + " (partial)" + clean.substring(dot) else "$clean (partial).mp4"
            copyToDownloads(part, name)
            "Saved the part that downloaded to Downloads/Quanttum. It may not play in every app."
        } catch (e: Exception) {
            "Couldn't save it: " + Util.friendly(e.message)
        }
    }

    // ---------------------------------------------------------------- scheduler

    /** Starts waiting downloads until the "at once" limit is reached. */
    private fun pump() {
        val toStart = ArrayList<String>()
        synchronized(this) {
            val running = _jobs.value.count { it.state == State.RUNNING } + starting.size
            var slots = Settings.parallel - running
            for (it in _jobs.value.asReversed()) { // oldest first
                if (slots <= 0) break
                if (it.state == State.QUEUED && starting.add(it.id)) { toStart += it.id; slots-- }
            }
        }
        toStart.forEach { id ->
            scope.launch {
                try {
                    runItem(id)
                } finally {
                    synchronized(this@DownloadCenter) { starting.remove(id); lastPush.remove(id) }
                    pump()
                }
            }
        }
    }

    private fun onMeteredNetwork(): Boolean {
        val cm = app.getSystemService(ConnectivityManager::class.java) ?: return false
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return false
        return !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
    }

    // ---------------------------------------------------------------- the download itself

    private fun request(item: Item, dir: File): YoutubeDLRequest {
        val req = YoutubeDLRequest(item.url)
        req.addOption("--no-playlist")
        req.addOption("--no-mtime")
        req.addOption("--embed-metadata")
        req.addOption("-o", dir.absolutePath + "/%(title).120B [%(id)s].%(ext)s")
        val q = item.quality
        if (q.audio) {
            req.addOption("-x")
            req.addOption("--audio-format", q.audioFormat)
            req.addOption("--audio-quality", "0")
        } else {
            val h = q.height
            val fmt = if (h == 0) "bv*+ba/b" else "bv*[height<=$h]+ba/b[height<=$h]/b"
            req.addOption("-f", fmt)
            // Prefer H.264 + AAC so the file plays in every gallery app.
            req.addOption("-S", "vcodec:h264,res,acodec:m4a")
            req.addOption("--merge-output-format", "mp4")
            if (Settings.subtitles) {
                req.addOption("--write-subs")
                req.addOption("--sub-langs", "en.*,en")
                req.addOption("--embed-subs")
            }
        }
        return req
    }

    private fun runItem(id: String) {
        val item = get(id) ?: return
        if (item.state != State.QUEUED) return
        if (Settings.wifiOnly && onMeteredNetwork()) {
            update(id) { it.copy(state = State.PAUSED, message = "Waiting for Wi-Fi — tap Resume once connected") }
            return
        }
        val dir = workDir(id).apply { mkdirs() }
        update(id) { it.copy(state = State.RUNNING, message = "Starting…") }

        var attempt = 0
        while (true) {
            try {
                YoutubeDL.getInstance().execute(request(item, dir), id) { progress, eta, _ ->
                    pushProgress(id, progress, eta)
                }
                break
            } catch (e: Exception) {
                val reason = synchronized(this) { stopReason.remove(id) }
                if (reason == "pause") {
                    update(id) { it.copy(state = State.PAUSED, message = "Paused — progress is kept") }
                    return
                }
                if (reason == "cancel") {
                    finishCanceled(id)
                    return
                }
                val text = e.message ?: e.toString()
                val hasPartial = dir.listFiles()?.any { it.length() > 0 } == true
                if (Util.isExpiry(text) && hasPartial && attempt < MAX_REFRESHES) {
                    attempt++
                    update(id, persist = false) { it.copy(message = "The link expired — fetching a fresh one…") }
                    continue
                }
                update(id) { it.copy(state = State.FAILED, message = Util.friendly(text)) }
                get(id)?.let { Notifier.finished(app, it) }
                return
            }
        }

        update(id, persist = false) { it.copy(progress = 1f, etaSeconds = 0, message = "Saving to Downloads…") }
        try {
            val saved = saveFinished(dir)
            workDir(id).deleteRecursively()
            update(id) {
                it.copy(state = State.DONE, progress = 1f, message = "Saved to Downloads/Quanttum",
                    outputUri = saved.first, outputName = saved.second)
            }
        } catch (e: Exception) {
            update(id) { it.copy(state = State.FAILED, message = "Couldn't save the file: " + Util.friendly(e.message)) }
        }
        get(id)?.let { Notifier.finished(app, it) }
    }

    private fun pushProgress(id: String, progress: Float, eta: Long) {
        val now = System.currentTimeMillis()
        val skip = synchronized(this) {
            val last = lastPush[id] ?: 0L
            if (now - last < 400) true else { lastPush[id] = now; false }
        }
        if (skip) return
        val p = (progress / 100f).coerceIn(0f, 1f)
        update(id, persist = false) {
            it.copy(progress = if (p > 0f) p else it.progress, etaSeconds = eta.coerceAtLeast(0),
                message = if (p >= 1f) "Finishing…" else "Downloading")
        }
    }

    /** Picks the finished file in [dir], copies it to Downloads/Quanttum and returns its (uri, name). */
    private fun saveFinished(dir: File): Pair<String, String> {
        val skip = setOf("part", "ytdl", "temp", "tmp", "json", "jpg", "jpeg", "png", "webp", "vtt", "srt")
        val file = dir.listFiles()
            ?.filter { it.isFile && it.extension.lowercase() !in skip && !it.name.contains(".part") }
            ?.maxByOrNull { it.length() }
            ?: throw IllegalStateException("yt-dlp finished but produced no file")
        return copyToDownloads(file, file.name) to file.name
    }

    private fun copyToDownloads(file: File, displayName: String): String {
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, displayName)
            put(MediaStore.Downloads.MIME_TYPE, Util.mime(displayName))
            put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Quanttum")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val resolver = app.contentResolver
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            ?: throw IllegalStateException("Android refused to create the file")
        try {
            resolver.openOutputStream(uri)?.use { out -> file.inputStream().use { it.copyTo(out) } }
                ?: throw IllegalStateException("Couldn't open the new file")
            values.clear()
            values.put(MediaStore.Downloads.IS_PENDING, 0)
            resolver.update(uri, values, null, null)
        } catch (e: Exception) {
            resolver.delete(uri, null, null)
            throw e
        }
        return uri.toString()
    }
}
