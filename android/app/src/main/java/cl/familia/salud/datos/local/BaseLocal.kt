package cl.familia.salud.datos.local

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.Transaction
import androidx.room.Upsert
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import cl.familia.salud.sesion.Cifrador
import java.security.SecureRandom
import kotlinx.coroutines.flow.Flow
import net.zetetic.database.sqlcipher.SupportOpenHelperFactory

/**
 * Copia local para usar la app sin conexión (spec offline-sync). Cada registro guarda el JSON tal como lo
 * entrega el servidor y las columnas necesarias para filtrar y programar alarmas.
 */
@Entity(tableName = "integrante")
data class IntegranteLocal(
    @PrimaryKey val id: String, val nombre: String, val parentesco: String, val acceso: String, val ultimoContacto: Long? = null,
)

@Entity(tableName = "atencion", indices = [Index("integranteId"), Index("fecha")])
data class AtencionLocal(
    @PrimaryKey val id: String, val integranteId: String, val fecha: Long?, val estado: String, val version: Int, val json: String,
)

@Entity(tableName = "medicamento", indices = [Index("integranteId")])
data class MedicamentoLocal(
    @PrimaryKey val id: String, val integranteId: String, val estado: String, val version: Int, val json: String,
)

/** Registro de una toma. `pendiente`: confirmada en este teléfono y aún no enviada. */
@Entity(tableName = "toma", indices = [Index("medicamentoId")])
data class TomaLocal(
    @PrimaryKey val id: String, val medicamentoId: String, val estado: String, val registradaPor: String?,
    val registrada: Long?, val pendiente: Boolean,
)

@Entity(tableName = "retiro", indices = [Index("integranteId")])
data class RetiroLocal(@PrimaryKey val id: String, val integranteId: String?, val encargado: Boolean, val json: String)

/** Escritura hecha sin conexión, con su clave de idempotencia. Estado: pendiente, conflicto o error. */
@Entity(tableName = "envio")
data class EnvioPendiente(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val clave: String,
    val metodo: String,
    val ruta: String,
    val cuerpo: String?,
    val descripcion: String,
    val creado: Long,
    val intentos: Int = 0,
    val estado: String = PENDIENTE,
    val respuesta: String? = null,
) {
    companion object {
        const val PENDIENTE = "pendiente"
        const val CONFLICTO = "conflicto"
        const val ERROR = "error"
    }
}

/** Ficha de emergencia completa; `reducida`: la versión que el titular autorizó a mostrar sin desbloquear. */
@Entity(tableName = "ficha")
data class FichaLocal(@PrimaryKey val integranteId: String, val json: String, val reducida: String?)

@Entity(tableName = "meta")
data class Meta(@PrimaryKey val clave: String, val valor: String)

@Dao
interface DaoLocal {
    @Query("SELECT * FROM integrante ORDER BY nombre") fun integrantes(): Flow<List<IntegranteLocal>>
    @Query("SELECT * FROM integrante") suspend fun listaIntegrantes(): List<IntegranteLocal>
    @Query("SELECT * FROM atencion WHERE fecha >= :desde AND fecha < :hasta ORDER BY fecha") fun agenda(desde: Long, hasta: Long): Flow<List<AtencionLocal>>
    @Query("SELECT * FROM atencion") suspend fun atenciones(): List<AtencionLocal>
    @Query("SELECT * FROM atencion WHERE integranteId = :integrante ORDER BY fecha DESC") fun atencionesDe(integrante: String): Flow<List<AtencionLocal>>
    @Query("SELECT * FROM atencion WHERE estado IN ('por_agendar', 'lista_espera') ORDER BY id") fun sinFecha(): Flow<List<AtencionLocal>>
    @Query("SELECT * FROM medicamento WHERE estado = 'activo'") suspend fun medicamentosActivos(): List<MedicamentoLocal>
    @Query("SELECT * FROM medicamento WHERE integranteId = :integrante AND estado = 'activo' ORDER BY id") fun medicamentos(integrante: String): Flow<List<MedicamentoLocal>>
    @Query("SELECT * FROM medicamento WHERE integranteId = :integrante AND estado <> 'activo' ORDER BY id") fun medicamentosInactivos(integrante: String): Flow<List<MedicamentoLocal>>
    @Query("SELECT * FROM toma WHERE medicamentoId = :medicamento") suspend fun tomas(medicamento: String): List<TomaLocal>
    @Query("SELECT * FROM toma WHERE id = :id") suspend fun toma(id: String): TomaLocal?
    @Query("SELECT * FROM retiro") fun retiros(): Flow<List<RetiroLocal>>
    @Query("SELECT * FROM envio ORDER BY id") fun envios(): Flow<List<EnvioPendiente>>
    @Query("SELECT * FROM envio WHERE estado = 'pendiente' ORDER BY id") suspend fun pendientes(): List<EnvioPendiente>
    @Query("SELECT COUNT(*) FROM envio") suspend fun cantidadEnvios(): Int
    @Query("SELECT COUNT(*) FROM envio WHERE estado = 'conflicto'") suspend fun cantidadConflictos(): Int
    @Query("DELETE FROM atencion") suspend fun quitarTodasAtenciones()
    @Query("DELETE FROM medicamento") suspend fun quitarTodosMedicamentos()
    @Query("DELETE FROM retiro") suspend fun quitarTodosRetiros()

    @Transaction
    suspend fun vaciarCopia() {
        quitarTodasAtenciones()
        quitarTodosMedicamentos()
        quitarTodosRetiros()
    }
    @Query("SELECT valor FROM meta WHERE clave = :clave") suspend fun meta(clave: String): String?
    @Query("SELECT * FROM ficha WHERE integranteId = :integrante") fun ficha(integrante: String): Flow<FichaLocal?>
    @Query("SELECT * FROM ficha WHERE reducida IS NOT NULL") suspend fun fichasReducidas(): List<FichaLocal>
    @Query("DELETE FROM ficha") suspend fun quitarFichas()
    @Upsert suspend fun guardarFichas(lista: List<FichaLocal>)

    @Upsert suspend fun guardarIntegrantes(lista: List<IntegranteLocal>)
    @Upsert suspend fun guardarAtenciones(lista: List<AtencionLocal>)
    @Upsert suspend fun guardarMedicamentos(lista: List<MedicamentoLocal>)
    @Upsert suspend fun guardarTomas(lista: List<TomaLocal>)
    @Upsert suspend fun guardarRetiros(lista: List<RetiroLocal>)
    @Upsert suspend fun guardarMeta(meta: Meta)
    @Insert suspend fun encolar(envio: EnvioPendiente): Long
    @Upsert suspend fun actualizarEnvio(envio: EnvioPendiente)

    @Query("DELETE FROM envio WHERE id = :id") suspend fun quitarEnvio(id: Long)
    @Query("DELETE FROM atencion WHERE id IN (:ids)") suspend fun quitarAtenciones(ids: List<String>)
    @Query("DELETE FROM retiro WHERE encargado = 1") suspend fun quitarRetirosEncargado()
    @Query("DELETE FROM integrante WHERE id NOT IN (:ids)") suspend fun quitarIntegrantesSalvo(ids: List<String>)
    @Query("DELETE FROM atencion WHERE integranteId NOT IN (:ids)") suspend fun quitarAtencionesSalvo(ids: List<String>)
    @Query("DELETE FROM toma WHERE medicamentoId IN (SELECT id FROM medicamento WHERE integranteId NOT IN (:ids))") suspend fun quitarTomasSalvo(ids: List<String>)
    @Query("DELETE FROM medicamento WHERE integranteId NOT IN (:ids)") suspend fun quitarMedicamentosSalvo(ids: List<String>)
    @Query("DELETE FROM retiro WHERE encargado = 0 AND integranteId NOT IN (:ids)") suspend fun quitarRetirosSalvo(ids: List<String>)

    /** Borra lo de integrantes que ya no son accesibles (spec offline-sync: pérdida de permiso). */
    @Transaction
    suspend fun conservarSolo(ids: List<String>) {
        quitarTomasSalvo(ids)
        quitarMedicamentosSalvo(ids)
        quitarAtencionesSalvo(ids)
        quitarRetirosSalvo(ids)
        quitarIntegrantesSalvo(ids)
    }
}

@Database(
    entities = [IntegranteLocal::class, AtencionLocal::class, MedicamentoLocal::class, TomaLocal::class,
        RetiroLocal::class, EnvioPendiente::class, Meta::class, FichaLocal::class],
    version = 3, exportSchema = false,
)
abstract class BaseLocal : RoomDatabase() {
    abstract fun dao(): DaoLocal

    companion object {
        const val ARCHIVO = "salud-familiar.db"

        val MIGRACION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("CREATE TABLE IF NOT EXISTS `ficha` (`integranteId` TEXT NOT NULL, `json` TEXT NOT NULL, `reducida` TEXT, PRIMARY KEY(`integranteId`))")
            }
        }
        val MIGRACION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE `integrante` ADD COLUMN `ultimoContacto` INTEGER")
            }
        }

        /** Abre la base cifrada con SQLCipher. La clave se genera al azar y se guarda cifrada con el Keystore. */
        fun abrir(contexto: Context, cifrador: Cifrador): BaseLocal {
            System.loadLibrary("sqlcipher")
            val (clave, nueva) = ClaveBase(contexto, cifrador).obtener()
            if (nueva) contexto.deleteDatabase(ARCHIVO) // sin la clave anterior el archivo ya no se puede leer
            return Room.databaseBuilder(contexto, BaseLocal::class.java, ARCHIVO)
                .openHelperFactory(SupportOpenHelperFactory(clave))
                .addMigrations(MIGRACION_1_2, MIGRACION_2_3)
                .build()
        }

        /** Cierra y elimina el archivo y su clave: sin la clave, una copia del archivo no sirve. */
        fun eliminar(contexto: Context, base: BaseLocal?) {
            base?.close()
            contexto.deleteDatabase(ARCHIVO)
            ClaveBase(contexto, null).borrar()
        }
    }
}

class ClaveBase(contexto: Context, private val cifrador: Cifrador?) {
    private val prefs = contexto.getSharedPreferences("base_local", Context.MODE_PRIVATE)

    fun obtener(): Pair<ByteArray, Boolean> {
        val c = requireNotNull(cifrador)
        prefs.getString(CLAVE, null)?.let { guardada ->
            runCatching { return c.descifrar(guardada).toByteArray(Charsets.ISO_8859_1) to false }
        }
        val nueva = ByteArray(32).also { SecureRandom().nextBytes(it) }
        prefs.edit().putString(CLAVE, c.cifrar(String(nueva, Charsets.ISO_8859_1))).commit()
        return nueva to true
    }

    fun borrar() {
        prefs.edit().clear().commit()
    }

    private companion object {
        const val CLAVE = "clave"
    }
}
