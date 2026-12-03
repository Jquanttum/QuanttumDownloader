package com.quanttum.downloader

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(onBack: () -> Unit, onShowWalkthrough: () -> Unit) {
    val engineVersion = remember { DownloadCenter.engineVersion() }
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = { Text("Settings") },
                navigationIcon = { TextButton(onClick = onBack) { Text("Back") } },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
            )
        },
    ) { pad ->
        Column(
            Modifier.fillMaxSize().padding(pad).padding(horizontal = 16.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Section("Downloading") {
                Text("Default quality", style = MaterialTheme.typography.titleSmall)
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Quality.entries.forEach { q ->
                        FilterChip(
                            selected = Settings.defaultQuality == q,
                            onClick = { Settings.saveDefaultQuality(q) },
                            label = { Text(q.label) },
                        )
                    }
                }
                Spacer(Modifier.height(4.dp))
                Text("Downloads at the same time", style = MaterialTheme.typography.titleSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    (1..3).forEach { n ->
                        FilterChip(selected = Settings.parallel == n, onClick = { Settings.saveParallel(n) }, label = { Text("$n") })
                    }
                }
                SwitchRow("Wi-Fi only", "Don't download on mobile data. Waiting downloads pause until you resume them on Wi-Fi.",
                    Settings.wifiOnly) { Settings.saveWifiOnly(it) }
                SwitchRow("Embed subtitles", "Adds English subtitles inside the video when the site has them (video only).",
                    Settings.subtitles) { Settings.saveSubtitles(it) }
            }
            Section("Keeping it working") {
                SwitchRow("Update yt-dlp weekly", "Sites change often. This quietly fetches the newest downloader engine about once a week.",
                    Settings.autoUpdate) { Settings.saveAutoUpdate(it) }
            }
            Section("About") {
                Text("Quanttum for Android 0.2.0", style = MaterialTheme.typography.titleSmall)
                Text("yt-dlp engine: ${engineVersion ?: "starting…"}", color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("Saved files: Downloads/Quanttum", color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    "Built on youtubedl-android (Apache-2.0), yt-dlp (Unlicense) and FFmpeg. " +
                        "Only download content you have the right to download.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                TextButton(onClick = onShowWalkthrough) { Text("Show the walkthrough again") }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
            content()
        }
    }
}

@Composable
private fun SwitchRow(title: String, detail: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
