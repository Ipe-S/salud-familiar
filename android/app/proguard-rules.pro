# Cliente generado (Retrofit + kotlinx.serialization)
-keepattributes Signature, InnerClasses, EnclosingMethod, RuntimeVisibleAnnotations, AnnotationDefault
-keep,allowobfuscation,allowshrinking interface retrofit2.Call
-keep,allowobfuscation,allowshrinking class retrofit2.Response
-keep,allowobfuscation,allowshrinking class kotlin.coroutines.Continuation
-keepclassmembers,allowobfuscation interface * { @retrofit2.http.* <methods>; }
-keep class cl.familia.salud.api.** { *; }
-dontwarn org.conscrypt.**
-dontwarn org.bouncycastle.**
-dontwarn org.openjsse.**

# SQLCipher usa JNI: sus clases nativas no deben renombrarse.
-keep class net.zetetic.database.** { *; }
-keep class net.zetetic.database.sqlcipher.** { *; }

# Rutas de navegación con tipos: Navigation obtiene su serializador por reflexión.
-keep class cl.familia.salud.ui.Ruta$* { *; }
