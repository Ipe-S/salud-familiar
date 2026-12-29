// Cliente generado desde openapi.json (exportado del servidor con scripts/exportar-openapi.sh).
plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.openapi.generator)
}

val generado = layout.buildDirectory.dir("generated/openapi")

openApiGenerate {
    generatorName.set("kotlin")
    inputSpec.set(file("openapi.json").absolutePath)
    outputDir.set(generado.get().asFile.absolutePath)
    packageName.set("cl.familia.salud.api")
    cleanupOutput.set(true)
    generateApiTests.set(false)
    generateModelTests.set(false)
    generateApiDocumentation.set(false)
    generateModelDocumentation.set(false)
    configOptions.set(
        mapOf(
            "library" to "jvm-retrofit2",
            "serializationLibrary" to "kotlinx_serialization",
            "useCoroutines" to "true",
            "dateLibrary" to "java8",
            "omitGradleWrapper" to "true",
            "sourceFolder" to "src/main/kotlin",
        )
    )
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

kotlin {
    compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    sourceSets["main"].kotlin.srcDir(generado.map { it.dir("src/main/kotlin") })
}

tasks.named("compileKotlin") { dependsOn("openApiGenerate") }

dependencies {
    api(libs.retrofit)
    api(libs.okhttp)
    api(libs.kotlinx.serialization.json)
    api(libs.retrofit.kotlinx)
    implementation(libs.retrofit.scalars)
    implementation(libs.okhttp.logging)
}
