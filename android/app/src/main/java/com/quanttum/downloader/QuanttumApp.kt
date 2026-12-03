package com.quanttum.downloader

import android.app.Application

class QuanttumApp : Application() {
    override fun onCreate() {
        super.onCreate()
        DownloadCenter.init(this)
    }
}
