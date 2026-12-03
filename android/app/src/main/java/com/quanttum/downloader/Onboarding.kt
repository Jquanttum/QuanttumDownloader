package com.quanttum.downloader

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.foundation.background
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.Box
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

private data class Page(val title: String, val body: String)

private val pages = listOf(
    Page(
        "Paste, share, download",
        "Copy a video link and paste it, or use Share → Quanttum from your browser or any app. " +
            "You'll see the title and picture before anything downloads.",
    ),
    Page(
        "Everything runs on your phone",
        "No computer, no account, no server. Finished videos and music are saved in Downloads/Quanttum, " +
            "so your Files and Gallery apps find them. Playlists work too: pick the videos you want.",
    ),
    Page(
        "Downloads that keep going",
        "Downloads continue in the background with a progress notification. Pause and resume any time; " +
            "if a link expires half-way, a fresh one is fetched for you. In Settings you can limit downloads to Wi-Fi.",
    ),
)

/** First-run walkthrough. [onDone] is called when the person finishes or skips. */
@Composable
fun Onboarding(onDone: () -> Unit) {
    var index by rememberSaveable { mutableIntStateOf(0) }
    val last = index == pages.lastIndex
    val page = pages[index]

    Column(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).safeDrawingPadding().padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
            if (!last) TextButton(onClick = onDone) { Text("Skip") }
        }
        Spacer(Modifier.weight(1f))
        Image(painterResource(R.drawable.logo), contentDescription = null, modifier = Modifier.size(112.dp).clip(CircleShape))
        Spacer(Modifier.height(28.dp))
        Text(page.title, style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
        Spacer(Modifier.height(12.dp))
        Text(page.body, style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.weight(1f))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            pages.indices.forEach { i ->
                Box(
                    Modifier.size(if (i == index) 10.dp else 8.dp).clip(CircleShape).background(
                        if (i == index) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
                    )
                )
            }
        }
        Spacer(Modifier.height(20.dp))
        Button(
            onClick = { if (last) onDone() else index++ },
            modifier = Modifier.fillMaxWidth(),
        ) { Text(if (last) "Allow notifications & start" else "Next") }
    }
}
