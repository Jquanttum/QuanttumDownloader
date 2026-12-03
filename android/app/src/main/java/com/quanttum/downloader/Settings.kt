package com.quanttum.downloader

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** The person's choices, saved on the phone. Reading a value inside a composable updates the screen when it changes. */
object Settings {
    private lateinit var sp: SharedPreferences

    var defaultQuality by mutableStateOf(Quality.BEST)
        private set
    var wifiOnly by mutableStateOf(false)
        private set
    var parallel by mutableStateOf(2)
        private set
    var subtitles by mutableStateOf(false)
        private set
    var autoUpdate by mutableStateOf(true)
        private set
    var setupDone by mutableStateOf(false)
        private set

    var lastUpdate: Long
        get() = sp.getLong("lastUpdate", 0L)
        set(v) { sp.edit().putLong("lastUpdate", v).apply() }

    fun init(ctx: Context) {
        sp = ctx.getSharedPreferences("settings", Context.MODE_PRIVATE)
        defaultQuality = Quality.from(sp.getString("quality", null))
        wifiOnly = sp.getBoolean("wifiOnly", false)
        parallel = sp.getInt("parallel", 2).coerceIn(1, 3)
        subtitles = sp.getBoolean("subtitles", false)
        autoUpdate = sp.getBoolean("autoUpdate", true)
        setupDone = sp.getBoolean("setupDone", false)
    }

    fun saveDefaultQuality(v: Quality) { defaultQuality = v; sp.edit().putString("quality", v.name).apply() }
    fun saveWifiOnly(v: Boolean) { wifiOnly = v; sp.edit().putBoolean("wifiOnly", v).apply() }
    fun saveParallel(v: Int) { parallel = v.coerceIn(1, 3); sp.edit().putInt("parallel", parallel).apply() }
    fun saveSubtitles(v: Boolean) { subtitles = v; sp.edit().putBoolean("subtitles", v).apply() }
    fun saveAutoUpdate(v: Boolean) { autoUpdate = v; sp.edit().putBoolean("autoUpdate", v).apply() }
    fun finishSetup() { setupDone = true; sp.edit().putBoolean("setupDone", true).apply() }
}
