plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}
android {
    namespace = "com.rebel.livery.mobile"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.rebel.livery.mobile"
        minSdk = 24
        targetSdk = 35
        versionCode = 10
        versionName = "0.9.0"
        ndk { abiFilters += if (providers.gradleProperty("emulator").isPresent) listOf("x86_64") else listOf("arm64-v8a") }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildTypes { release { isMinifyEnabled = false } }
}
chaquopy {
    defaultConfig {
        version = "3.12"
        pip {
            install("numpy==1.26.2")
            install("Pillow==11.0.0")
            // Optional locally built CPython 3.12 Android wheel; default uses tested NumPy fallback.
            providers.gradleProperty("scipyWheel").orNull?.let { install(it) }
        }
    }
}
dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
}
