package com.quanttum.downloader

import android.content.ContentValues
import android.content.Context
import android.os.Environment
import android.provider.MediaStore
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

/**
 * Everything that downloads lives here: the queue, yt-dlp, saving to the Downloads folder.
 * The UI only watches [jobs] and calls the functions below.
 */
object DownloadCenter {
    private const val MAX_REFRESHES = 3
    private const val MAX_PARALLEL = 2

    private lateinit var app: Context
    private lateinit var store: Store
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val gate = Semaphore(MAX_PARALLEL)
    private val tasks = ConcurrentHashMap<String, Job>()
    private val stopReason = ConcurrentHashMap<String, String>() // id -> "pause" | "cancel"
    private val lastPush = ConcurrentHashMap<String, Long>()

    private val _jobs = MutableStateFlow<List<Item>>(emptyList())
    val jobs: StateFlow<List<Item>> = _jobs.asStateFlow()

    private val _engine = MutableStateFlow<Engine>(Engine.Loading)
    val engine: StateFlow<Engine> = _engine.asStateFlow()

    fun init(context: Context) {
        app = context.applicationContext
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
            }
        }
    }

    // ---------------------------------------------------------------- list helpers

    private fun get(id: String) = _jobs.value.firstOrNull { it.id == id }

    private fun update(id: String, persist: Boolean = true, change: (Item) -> Item) {
        _jobs.value = _jobs.value.map { if (it.id == id) change(it) else it }
        if (persist) store.save(_jobs.value)
    }

    private fun workDir(id: String): File =
        File(app.getExternalFilesDir(null) ?: app.filesDir, "work/$id")

    // ---------------------------------------------------------------- engine

    private suspend fun awaitEngine() {
        val e = _engine.first { it !is Engine.Loading }
        if (e is Engine.Broken) throw IllegalStateException(e.reason)
    }

    /** Looks a link up: title, thumbnail, length. */
    suspend fun analyse(url: String): Info = withContext(Dispatchers.IO) {
        awaitEngine()
        val req = YoutubeDLRequest(url)
        req.addOption("--no-playlist")
        val info = YoutubeDL.getInstance().getInfo(req)
        Info(
            url = url,
            title = info.title?.takeIf { it.isNotBlank() } ?: "Video",
            thumbnail = info.thumbnail,
            uploader = info.uploader,
            seconds = info.duration,
        )
    }

    /** Pulls the newest yt-dlp so sites that changed keep working. Returns a short message. */
    suspend fun updateEngine(): String = withContext(Dispatchers.IO) {
        awaitEngine()
        YoutubeDL.getInstance().updateYoutubeDL(app)
        YoutubeDL.getInstance().version(app)?.let { "yt-dlp is now at $it" } ?: "yt-dlp is up to date"
    }

    fun engineVersion(): String? = runCatching { YoutubeDL.getInstance().version(app) }.getOrNull()

    // ---------------------------------------------------------------- user actions

    fun enqueue(info: Info, quality: Quality) {
        val item = Item(
            id = UUID.randomUUID().toString(),
            url = info.url,
            title = info.title,
            thumbnail = info.thumbnail,
            quality = quality,
            message = "Waiting…",
        )
        _jobs.value = listOf(item) + _jobs.value
        store.save(_jobs.value)
        launchJob(item.id)
    }

    fun pause(id: String) {
        val item = get(id) ?: return
        if (!item.active) return
        stopReason[id] = "pause"
        if (item.state == State.QUEUED) {
            tasks.remove(id)?.cancel()
            update(id) { it.copy(state = State.PAUSED, message = "Paused") }
        } else {
            runCatching { YoutubeDL.getInstance().destroyProcessById(id) }
        }
    }

    fun resume(id: String) {
        val item = get(id) ?: return
        if (item.state != State.PAUSED && item.state != State.FAILED && item.state != State.CANCELED) return
        update(id) { it.copy(state = State.QUEUED, message = "Waiting…") }
        launchJob(id)
    }

    fun cancel(id: String) {
        val item = get(id) ?: return
        stopReason[id] = "cancel"
        when {
            item.state == State.RUNNING -> runCatching { YoutubeDL.getInstance().destroyProcessById(id) }
            item.active -> {
                tasks.remove(id)?.cancel()
                finishCanceled(id)
            }
            item.state == State.PAUSED -> finishCanceled(id)
        }
    }

    /** Takes a row off the list. A finished file already in Downloads is left alone. */
    fun remove(id: String) {
        val item = get(id) ?: return
        if (item.state == State.RUNNING) return
        tasks.remove(id)?.cancel()
        if (item.state != State.DONE) workDir(id).deleteRecursively()
        _jobs.value = _jobs.value.filterNot { it.id == id }
        store.save(_jobs.value)
    }

    fun clearFinished() {
        _jobs.value.filter { it.state == State.DONE || it.state == State.CANCELED }.forEach { remove(it.id) }
    }

    private fun finishCanceled(id: String) {
        workDir(id).deleteRecursively()
        stopReason.remove(id)
        update(id) { it.copy(state = State.CANCELED, message = "Canceled", progress = 0f) }
    }

    // ---------------------------------------------------------------- the download itself

    private fun launchJob(id: String) {
        DownloadService.start(app)
        stopReason.remove(id)
        tasks[id] = scope.launch {
            gate.withPermit {
                if (get(id)?.state == State.QUEUED) runItem(id)
            }
            tasks.remove(id)
        }
    }

    private fun request(item: Item, dir: File): YoutubeDLRequest {
        val req = YoutubeDLRequest(item.url)
        req.addOption("--no-playlist")
        req.addOption("--no-mtime")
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
        }
        return req
    }

    private fun runItem(id: String) {
        val item = get(id) ?: return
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
                val reason = stopReason.remove(id)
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
            val saved = saveToDownloads(dir)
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
        if (now - (lastPush[id] ?: 0L) < 400) return
        lastPush[id] = now
        val p = (progress / 100f).coerceIn(0f, 1f)
        update(id, persist = false) {
            it.copy(progress = if (p > 0f) p else it.progress, etaSeconds = eta.coerceAtLeast(0),
                message = if (p >= 1f) "Finishing…" else "Downloading")
        }
    }

    /** Copies the finished file into Downloads/Quanttum and returns its (uri, name). */
    private fun saveToDownloads(dir: File): Pair<String, String> {
        val skip = setOf("part", "ytdl", "temp", "tmp", "json", "jpg", "jpeg", "png", "webp", "vtt", "srt")
        val file = dir.listFiles()
            ?.filter { it.isFile && it.extension.lowercase() !in skip && !it.name.contains(".part") }
            ?.maxByOrNull { it.length() }
            ?: throw IllegalStateException("yt-dlp finished but produced no file")

        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, file.name)
            put(MediaStore.Downloads.MIME_TYPE, Util.mime(file.name))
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
        return uri.toString() to file.name
    }
}
