package cl.familia.salud.ui.documentos

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.ParcelFileDescriptor
import java.io.ByteArrayOutputStream
import java.io.File

/** Abre un PDF dentro de la app: el archivo queda en la caché privada y se borra apenas se dibuja. */
fun paginasPdf(contexto: Context, contenido: ByteArray, ancho: Int = 1400): List<Bitmap> {
    val archivo = File.createTempFile("visor", ".pdf", contexto.cacheDir)
    try {
        archivo.writeBytes(contenido)
        ParcelFileDescriptor.open(archivo, ParcelFileDescriptor.MODE_READ_ONLY).use { fd ->
            PdfRenderer(fd).use { pdf ->
                return (0 until minOf(pdf.pageCount, 30)).map { i ->
                    pdf.openPage(i).use { p ->
                        Bitmap.createBitmap(ancho, ancho * p.height / p.width, Bitmap.Config.ARGB_8888).also {
                            it.eraseColor(Color.WHITE)
                            p.render(it, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                        }
                    }
                }
            }
        }
    } finally {
        archivo.delete()
    }
}

fun imagen(contenido: ByteArray): Bitmap? = BitmapFactory.decodeByteArray(contenido, 0, contenido.size)

/** La foto escaneada se reduce a 2000 px y se recomprime antes de subirla (design D2). */
fun comprimir(contexto: Context, uri: Uri, maximo: Int = 2000): ByteArray {
    val opciones = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    contexto.contentResolver.openInputStream(uri)!!.use { BitmapFactory.decodeStream(it, null, opciones) }
    var escala = 1
    while (maxOf(opciones.outWidth, opciones.outHeight) / (escala * 2) >= maximo) escala *= 2
    val bitmap = contexto.contentResolver.openInputStream(uri)!!.use {
        BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = escala })
    }!!
    val lado = maxOf(bitmap.width, bitmap.height)
    val final = if (lado > maximo) Bitmap.createScaledBitmap(bitmap, bitmap.width * maximo / lado, bitmap.height * maximo / lado, true) else bitmap
    return ByteArrayOutputStream().use { final.compress(Bitmap.CompressFormat.JPEG, 82, it); it.toByteArray() }
}
