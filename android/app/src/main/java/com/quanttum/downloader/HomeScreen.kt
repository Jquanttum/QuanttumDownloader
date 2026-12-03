package com.quanttum.downloader

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.URL

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    incoming: MutableState<String?>,
    readClipboard: () -> String?,
    openFile: (uri: String, name: String) -> Unit,
) {
    val jobs by DownloadCenter.jobs.collectAsState()
    val engine by DownloadCenter.engine.collectAsState()
    val snack = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    var link by rememberSaveable { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var info by remember { mutableStateOf<Info?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var quality by rememberSaveable { mutableStateOf(Quality.BEST.name) }
    var menu by remember { mutableStateOf(false) }
    var updating by remember { mutableStateOf(false) }

    fun analyse() {
        val url = Util.firstUrl(link) ?: run { error = "Paste a link that starts with http"; return }
        link = url
        busy = true; error = null; info = null
        scope.launch {
            try {
                info = DownloadCenter.analyse(url)
            } catch (e: Exception) {
                error = Util.friendly(e.message ?: e.toString())
            } finally {
                busy = false
            }
        }
    }

    // A link shared from another app is analysed right away.
    LaunchedEffect(incoming.value) {
        incoming.value?.let { link = it; incoming.value = null; analyse() }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(snack) },
        topBar = {
            TopAppBar(
                title = { Text("Quanttum") },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
                actions = {
                    TextButton(onClick = { menu = true }) { Text("Menu") }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(
                            text = { Text(if (updating) "Updating…" else "Update yt-dlp") },
                            enabled = !updating && engine is Engine.Ready,
                            onClick = {
                                menu = false; updating = true
                                scope.launch {
                                    val msg = try { DownloadCenter.updateEngine() } catch (e: Exception) { Util.friendly(e.message) }
                                    updating = false
                                    snack.showSnackbar(msg)
                                }
                            },
                        )
                        DropdownMenuItem(
                            text = { Text("Clear finished") },
                            onClick = { menu = false; DownloadCenter.clearFinished() },
                        )
                    }
                },
            )
        },
    ) { pad ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(pad).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                when (val e = engine) {
                    is Engine.Loading -> Text("Getting the downloader ready… (first start takes a moment)",
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    is Engine.Broken -> Text("The downloader couldn't start: ${e.reason}", color = MaterialTheme.colorScheme.error)
                    Engine.Ready -> {}
                }
            }
            item {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        OutlinedTextField(
                            value = link,
                            onValueChange = { link = it; error = null },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text("Video link") },
                            singleLine = true,
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TextButton(onClick = { readClipboard()?.let { link = it; analyse() } ?: run { error = "No link on the clipboard" } }) {
                                Text("Paste")
                            }
                            Button(onClick = { analyse() }, enabled = !busy && link.isNotBlank() && engine is Engine.Ready) {
                                Text("Check link")
                            }
                            if (busy) CircularProgressIndicator(Modifier.size(28.dp).align(Alignment.CenterVertically), strokeWidth = 3.dp)
                        }
                        error?.let { Text(it, color = MaterialTheme.colorScheme.error) }

                        info?.let { found ->
                            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                Thumb(found.thumbnail, Modifier.width(120.dp).height(68.dp))
                                Column(Modifier.weight(1f)) {
                                    Text(found.title, maxLines = 3, overflow = TextOverflow.Ellipsis,
                                        style = MaterialTheme.typography.titleSmall)
                                    val meta = listOfNotNull(found.uploader, Util.duration(found.seconds).ifBlank { null })
                                    if (meta.isNotEmpty()) Text(meta.joinToString(" · "), style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Quality.entries.forEach { q ->
                                    FilterChip(selected = quality == q.name, onClick = { quality = q.name }, label = { Text(q.label) })
                                }
                            }
                            Button(
                                onClick = {
                                    DownloadCenter.enqueue(found, Quality.from(quality))
                                    info = null; link = ""
                                },
                                modifier = Modifier.fillMaxWidth(),
                            ) { Text("Download") }
                        }
                    }
                }
            }
            if (jobs.isEmpty()) {
                item {
                    Text("Nothing here yet. Paste a link above, or use Share → Quanttum from your browser.",
                        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 24.dp))
                }
            }
            items(jobs, key = { it.id }) { job -> JobRow(job, openFile) }
            item { Spacer(Modifier.height(24.dp)) }
        }
    }
}

@Composable
private fun JobRow(job: Item, openFile: (String, String) -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Thumb(job.thumbnail, Modifier.width(96.dp).height(54.dp))
                Column(Modifier.weight(1f)) {
                    Text(job.title, maxLines = 2, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.titleSmall)
                    Text(job.quality.label, style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            if (job.state == State.RUNNING || job.state == State.QUEUED || job.state == State.PAUSED) {
                if (job.state == State.RUNNING && job.progress <= 0f) LinearProgressIndicator(Modifier.fillMaxWidth())
                else LinearProgressIndicator(progress = { job.progress }, modifier = Modifier.fillMaxWidth())
            }
            val status = buildString {
                append(job.message)
                if (job.state == State.RUNNING && job.progress > 0f) append(" · ${(job.progress * 100).toInt()}%")
                if (job.state == State.RUNNING && job.etaSeconds > 0) append(" · ${Util.eta(job.etaSeconds)}")
            }
            Text(status, style = MaterialTheme.typography.bodySmall,
                color = if (job.state == State.FAILED) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                when (job.state) {
                    State.QUEUED, State.RUNNING -> {
                        TextButton(onClick = { DownloadCenter.pause(job.id) }) { Text("Pause") }
                        TextButton(onClick = { DownloadCenter.cancel(job.id) }) { Text("Cancel") }
                    }
                    State.PAUSED -> {
                        TextButton(onClick = { DownloadCenter.resume(job.id) }) { Text("Resume") }
                        TextButton(onClick = { DownloadCenter.cancel(job.id) }) { Text("Cancel") }
                    }
                    State.FAILED, State.CANCELED -> {
                        TextButton(onClick = { DownloadCenter.resume(job.id) }) { Text("Retry") }
                        TextButton(onClick = { DownloadCenter.remove(job.id) }) { Text("Remove") }
                    }
                    State.DONE -> {
                        val uri = job.outputUri
                        if (uri != null) TextButton(onClick = { openFile(uri, job.outputName ?: "") }) { Text("Open") }
                        TextButton(onClick = { DownloadCenter.remove(job.id) }) { Text("Remove") }
                    }
                }
            }
        }
    }
}

@Composable
private fun Thumb(url: String?, modifier: Modifier) {
    val bmp by produceState<Bitmap?>(null, url) {
        value = if (url.isNullOrBlank()) null else withContext(Dispatchers.IO) {
            runCatching {
                URL(url).openStream().use { BitmapFactory.decodeStream(it) }
            }.getOrNull()
        }
    }
    Box(modifier.clip(RoundedCornerShape(8.dp)).background(MaterialTheme.colorScheme.surfaceVariant)) {
        bmp?.let {
            Image(it.asImageBitmap(), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
    }
}
