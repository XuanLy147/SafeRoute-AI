import java.util.Properties

plugins { id("com.android.application") }

val localConfig = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
// Debug origin can be configured locally without committing per-device settings.
val debugApiBaseUrl = providers.gradleProperty("API_BASE_URL")
    .orElse(providers.environmentVariable("API_BASE_URL"))
    .orElse(localConfig.getProperty("API_BASE_URL", "http://10.0.2.2:8000/"))

android {
    namespace = "com.comeforfood.saferoute"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.comeforfood.saferoute"
        minSdk = 26
        targetSdk = 35
        versionCode = 2
        versionName = "1.0.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures { viewBinding = true; buildConfig = true }
    // Release key stays outside the repository; without it the release APK is unsigned.
    val keystore = providers.environmentVariable("SAFEROUTE_KEYSTORE").orNull
    if (keystore != null) signingConfigs.create("release") {
        storeFile = file(keystore)
        storePassword = providers.environmentVariable("SAFEROUTE_KEYSTORE_PASSWORD").get()
        keyAlias = providers.environmentVariable("SAFEROUTE_KEY_ALIAS").get()
        keyPassword = providers.environmentVariable("SAFEROUTE_KEY_PASSWORD").get()
    }
    buildTypes {
        debug { buildConfigField("String", "API_BASE_URL", "\"" + debugApiBaseUrl.get() + "\"") }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
            buildConfigField("String", "API_BASE_URL", "\"" + providers.gradleProperty("API_BASE_URL").orElse("https://localhost/").get() + "\"")
        }
    }
    testOptions {
        unitTests.isIncludeAndroidResources = true
        unitTests.all {
            // Test classes are independent: each fork has its own Robolectric sandbox.
            it.maxParallelForks = (Runtime.getRuntime().availableProcessors() / 3).coerceIn(1, 4)
            // Optional Windows 8.3 path for Robolectric runtime caches under a user name with spaces.
            providers.gradleProperty("robolectricRuntimeDir").orNull?.let { directory ->
                it.systemProperty("robolectric.dependency.dir", directory)
            }
            // Reproduce Linux CI name resolution (localhost = 127.0.0.1 and ::1): -PtestHostsFile=path
            providers.gradleProperty("testHostsFile").orNull?.let { file -> it.systemProperty("jdk.net.hosts.file", file) }
            // Design review gallery (ScreenshotGalleryTest): -Pscreenshots[=outputDir]
            providers.gradleProperty("screenshots").orNull?.let { dir ->
                it.systemProperty("saferoute.screenshots", "true")
                if (dir.isNotBlank() && dir != "true") it.systemProperty("saferoute.screenshots.dir", dir)
                it.outputs.upToDateWhen { false }
            }
            it.jvmArgs(
                "--add-opens=java.base/java.lang=ALL-UNNAMED",
                "--add-opens=java.base/java.util=ALL-UNNAMED",
                "--add-opens=java.base/java.io=ALL-UNNAMED",
                "--add-opens=java.base/java.net=ALL-UNNAMED",
                "--add-opens=java.base/java.security=ALL-UNNAMED",
                "--add-opens=java.base/java.text=ALL-UNNAMED",
                "--add-opens=java.base/jdk.internal.access=ALL-UNNAMED",
                "--add-opens=java.desktop/java.awt.font=ALL-UNNAMED",
                "--add-opens=jdk.compiler/com.sun.tools.javac.api=ALL-UNNAMED"
            )
        }
    }
}
dependencies {
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    implementation("com.google.code.gson:gson:2.10.1")
    implementation("androidx.constraintlayout:constraintlayout:2.1.4")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("androidx.exifinterface:exifinterface:1.3.7")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.work:work-runtime:2.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-savedstate:2.8.7")
    implementation("androidx.lifecycle:lifecycle-livedata:2.8.7")
    implementation("org.maplibre.gl:android-sdk:11.8.0")
    implementation("com.google.android.gms:play-services-location:21.3.0")
    androidTestImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test:core:1.6.1")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.17")
}
