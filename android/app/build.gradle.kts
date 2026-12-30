import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

// URL del servidor. Definirla en local.properties (saludFamiliar.apiUrl=https://nodo-casa.<tailnet>.ts.net:8443/)
// o con -PsaludFamiliar.apiUrl=... al compilar. Sin valor, la versión de depuración usa el servidor del PC
// visto desde el emulador.
val propiedadesLocales = Properties().apply {
    rootProject.file("local.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}
// Firma de publicación: android/keystore.properties (fuera de git). Ver docs/android-distribucion.md.
val firma = Properties().apply {
    rootProject.file("keystore.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}

val apiUrl: String = (findProperty("saludFamiliar.apiUrl") as String?)
    ?: propiedadesLocales.getProperty("saludFamiliar.apiUrl")
    ?: ""

// Push con Firebase (opcional). Datos de la app Android del proyecto Firebase; sin ellos la app se entera
// de los avisos por la sincronización periódica. Ver docs/avisos.md.
fun propiedad(nombre: String): String = (findProperty(nombre) as String?) ?: propiedadesLocales.getProperty(nombre) ?: ""
val fcm = listOf("proyecto", "appId", "apiKey", "remitente").associateWith { propiedad("saludFamiliar.fcm.$it") }

android {
    namespace = "cl.familia.salud"
    compileSdk = 36

    defaultConfig {
        applicationId = "cl.familia.salud"
        minSdk = 26
        targetSdk = 36
        versionCode = 24
        versionName = "0.8.0"
        fcm.forEach { (clave, valor) -> buildConfigField("String", "FCM_${clave.uppercase()}", "\"$valor\"") }
    }

    signingConfigs {
        if (!firma.isEmpty) {
            create("release") {
                storeFile = rootProject.file(firma.getProperty("storeFile"))
                storePassword = firma.getProperty("storePassword")
                keyAlias = firma.getProperty("keyAlias")
                keyPassword = firma.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            buildConfigField("String", "API_URL", "\"${apiUrl.ifEmpty { "http://10.0.2.2:8090/" }}\"")
        }
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField("String", "API_URL", "\"$apiUrl\"")
            signingConfig = signingConfigs.findByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions {
        unitTests.isIncludeAndroidResources = true
    }
}

dependencies {
    implementation(project(":api"))
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons)
    implementation(libs.androidx.lifecycle.process)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.biometric)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.sqlcipher)
    implementation(libs.androidx.sqlite)
    implementation(libs.androidx.work)
    implementation(libs.mlkit.document.scanner)
    implementation(libs.firebase.messaging)
    debugImplementation(libs.androidx.compose.ui.tooling)
    debugImplementation(libs.androidx.compose.ui.test.manifest)

    testImplementation(libs.junit)
    testImplementation(libs.androidx.navigation.testing)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.robolectric)
    testImplementation(libs.androidx.test.core)
    testImplementation(libs.androidx.test.junit)
    testImplementation(libs.androidx.work.testing)
    testImplementation(platform(libs.androidx.compose.bom))
    testImplementation(libs.androidx.compose.ui.test.junit4)
}
