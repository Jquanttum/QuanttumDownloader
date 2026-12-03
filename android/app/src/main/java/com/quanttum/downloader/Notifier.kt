package com.quanttum.downloader

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

object Notifier {
    const val CH_PROGRESS = "progress"
    const val CH_DONE = "done"
    const val ID_SERVICE = 1

    fun createChannels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CH_PROGRESS, "Downloads in progress", NotificationManager.IMPORTANCE_LOW)
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_DONE, "Finished downloads", NotificationManager.IMPORTANCE_DEFAULT)
        )
    }

    private fun openApp(ctx: Context): PendingIntent = PendingIntent.getActivity(
        ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
    )

    fun progress(ctx: Context, items: List<Item>): Notification {
        val running = items.filter { it.state == State.RUNNING }
        val queued = items.count { it.state == State.QUEUED }
        val first = running.firstOrNull()
        val title = when {
            first != null -> first.title
            queued > 0 -> "Waiting to start…"
            else -> "Quanttum"
        }
        val extra = (running.size + queued - 1).coerceAtLeast(0)
        val text = buildString {
            if (first != null) append("${(first.progress * 100).toInt()}%")
            if (first != null && first.etaSeconds > 0) append(" · ${Util.eta(first.etaSeconds)}")
            if (extra > 0) append("  (+$extra more)")
        }
        return NotificationCompat.Builder(ctx, CH_PROGRESS)
            .setSmallIcon(R.drawable.ic_stat)
            .setContentTitle(title)
            .setContentText(text)
            .setOnlyAlertOnce(true)
            .setOngoing(true)
            .setContentIntent(openApp(ctx))
            .setProgress(100, ((first?.progress ?: 0f) * 100).toInt(), first == null || first.progress <= 0f)
            .build()
    }

    fun finished(ctx: Context, item: Item) {
        if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val n = NotificationCompat.Builder(ctx, CH_DONE)
            .setSmallIcon(R.drawable.ic_stat)
            .setContentTitle(if (item.state == State.DONE) "Download finished" else "Download failed")
            .setContentText(if (item.state == State.DONE) item.title else item.message.ifBlank { item.title })
            .setAutoCancel(true)
            .setContentIntent(openApp(ctx))
            .build()
        NotificationManagerCompat.from(ctx).notify(item.id.hashCode(), n)
    }
}
