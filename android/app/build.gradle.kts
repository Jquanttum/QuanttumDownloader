plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

val ytdlp = "0.18.1"

android {
    namespace = "com.quanttum.downloader"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.quanttum.downloader"
        minSdk = 29            // Android 10+: lets us save to Downloads through MediaStore, no storage permission
        targetSdk = 35
        versionCode = 5
        versionName = "0.2.3"
    }

    // One APK per CPU type (Python + FFmpeg are bundled per ABI), so each phone installs only its own.
    splits {
        abi {
            isEnable = true
            reset()
            include("arm64-v8a", "armeabi-v7a", "x86_64")
            isUniversalApk = false
        }
    }

    // A real release key is used when the build provides one (GitHub secrets); otherwise the debug key.
    val keystorePath: String? = System.getenv("QUANTTUM_KEYSTORE")
    if (!keystorePath.isNullOrBlank() && file(keystorePath).exists()) {
        signingConfigs {
            create("quanttum") {
                storeFile = file(keystorePath)
                storePassword = System.getenv("QUANTTUM_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("QUANTTUM_KEY_ALIAS")
                keyPassword = System.getenv("QUANTTUM_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("quanttum") ?: signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }

    packaging {
        // yt-dlp's Python and FFmpeg ship as native libraries that are unpacked at install time.
        jniLibs { useLegacyPackaging = true }
    }
}

dependencies {
    implementation("io.github.junkfood02.youtubedl-android:library:$ytdlp")
    implementation("io.github.junkfood02.youtubedl-android:ffmpeg:$ytdlp")

    implementation(platform("androidx.compose:compose-bom:2024.10.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}
