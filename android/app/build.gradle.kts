import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
}

// The key that signs the app stays on the PC, outside the repository. An update must be signed with the same one.
val key = Properties().apply { File(System.getProperty("user.home"), ".config/martin/android-key.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) } }

android {
    namespace = "os.martin.phone"
    compileSdk { version = release(37) { minorApiLevel = 2 } }
    defaultConfig {
        applicationId = "os.martin.phone"
        minSdk = 31
        targetSdk = 37
        versionCode = 7
        versionName = "0.5.0"
        ndk { abiFilters += "arm64-v8a" } // Gemma's engine is big, and every phone that can run her is one of these
    }
    signingConfigs {
        if (key.isNotEmpty()) create("own") {
            storeFile = file(key.getProperty("file"))
            storePassword = key.getProperty("password")
            keyAlias = "martin"
            keyPassword = key.getProperty("password")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("own")
        }
    }
    buildFeatures { compose = true }
    testOptions {
        unitTests.isIncludeAndroidResources = true
        unitTests.all { it.systemProperty("roborazzi.test.record", "true") }
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.12.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.13.1")
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    implementation("com.google.ai.edge.litertlm:litertlm-android:0.21.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.18.1")
    testImplementation("io.github.takahirom.roborazzi:roborazzi:1.84.0")
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
