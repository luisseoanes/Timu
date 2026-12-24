import type { ClinicaRead } from '@/types'

/** Cómo sale un aliado en la portada pública (R3-PUB-04). Se edita con lo demás, en `EditorAliado`. */
export function EnLaPortada({ clinica: c }: { clinica: ClinicaRead }) {
  return (
    <section className="bloque" aria-labelledby="clinica-portada">
      <h3 id="clinica-portada">En la portada</h3>
      {c.en_portada && !c.activa && <p className="admin-nota">Está inactivo. Vuelve a salir en la portada cuando se active.</p>}
      {!c.en_portada && <p className="admin-nota">No sale en la portada. Quien entra a timu.com.co no lo ve en la red de aliados.</p>}
      {(c.en_portada || c.logo_url || c.presentacion) && (
        <div className="aliada-portada">
          {c.logo_url && <img className="aliada-logo" src={c.logo_url} alt={`Logo de ${c.nombre}`} />}
          <dl className="ficha">
            {c.en_portada && (
              <div>
                <dt>Lugar en la red</dt>
                <dd className="numero">{c.orden_portada}</dd>
              </div>
            )}
            <div className="ancho">
              <dt>Presentación</dt>
              <dd>{c.presentacion ?? <span className="apagado">Sin escribir</span>}</dd>
            </div>
          </dl>
        </div>
      )}
    </section>
  )
}
