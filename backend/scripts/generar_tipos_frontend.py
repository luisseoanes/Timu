"""Genera frontend/src/types/api.ts y frontend/src/test/contrato-api.json desde el OpenAPI.

Los tipos del frontend son el espejo de los schemas de Pydantic (docs/frontend/
conventions.md). Generarlos evita que se desvien: si cambia un schema, se corre esto en
el mismo cambio de codigo. El contrato es lo que la API acepta en cada ruta (parametros de
consulta y cuerpo JSON): las pruebas del panel validan contra el cada peticion que sale
(`frontend/src/test/contrato.ts`), para que una simulacion no tape una peticion que la API
rechaza o ignora. Que los dos esten al dia lo vigila
`test_los_tipos_y_el_contrato_del_panel_estan_al_dia`.

Uso:  cd backend && python scripts/generar_tipos_frontend.py
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

os.environ.setdefault("ENVIRONMENT", "test")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402

DESTINO = Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.ts"
CONTRATO = Path(__file__).resolve().parents[2] / "frontend" / "src" / "test" / "contrato-api.json"

# Lo que consume el panel. Agregar aqui un schema nuevo cuando una pantalla lo use.
ESQUEMAS = [
    "Rol",
    "EstadoAfiliacion",
    "LineaWhatsApp",
    "ModoAtencion",
    "EstadoServicio",
    "TipoDocumento",
    "CategoriaDocumento",
    "MascotaRead",
    "ContactoRead",
    "DocumentoRead",
    "FamiliaRead",
    "FamiliaParaSuprimir",
    "PlantillaFaltante",
    "CambioHistorial",
    "UsuarioRead",
    "MiembroEquipo",
    "EstadoEnlace",
    "CiudadRead",
    "ModoCambiado",
    "AtencionEnCasa",
    "EspecieRead",
    "CampoOpcional",
    "PasoTipoRead",
    "TipoBeneficioRead",
    "TipoServicioRead",
    "EsquemaPreventivoRead",
    "Periodicidad",
    "ColorPlan",
    "EstacionRead",
    "PlanDeFamiliaRead",
    "LineaFamiliaRead",
    "EstadoPago",
    "TarifaRead",
    "TarifaPeriodicidadRead",
    "PlanRead",
    "CotizacionRead",
    "PeludoCotizadoRead",
    "BeneficioRead",
    "AdicionalRead",
    "ContratoListado",
    "PlanDelContrato",
    "RecuentosCartera",
    "ContratoRead",
    "CuotaRead",
    "PagoRead",
    "PeludoContratoRead",
    "ProximoCobro",
    "EstadoCuenta",
    "EventoPasarelaRead",
    "TareaRead",
    "TareaListado",
    "PersonaDeTarea",
    "FamiliaDeTarea",
    "ServicioDeTarea",
    "ServicioRead",
    "AvisoAlCancelarRead",
    "AvisoAlReprogramarRead",
    "ElegibilidadPortal",
    "CambioPortal",
    "ServicioListado",
    "FamiliaDeServicio",
    "MascotaDeServicio",
    "PendienteRead",
    "CupoBeneficioRead",
    "ResumenServiciosRead",
    "PasoRead",
    "CupoRead",
    "TipoEnSuLugar",
    "ElegibilidadRead",
    "EventoRead",
    "EventoBandeja",
    "FamiliaBandeja",
    "RecuentosBandeja",
    "VisitaPreventivo",
    "CarnetEmitidoRead",
    "AdjuntoRead",
    "FormulaRead",
    "PlanificacionRead",
    "EstadoRuta",
    "EstadoParada",
    "FamiliaDeParada",
    "MascotaDeParada",
    "PorRutearRead",
    "ParadaRead",
    "RutaRead",
    "CampanaRead",
    "SegmentoRead",
    "EjecucionRead",
    "InteresadoRead",
    "ConversacionRead",
    "ConversacionDelInteresado",
    "RecuentosEmbudo",
    "RecuentosRemisiones",
    "RecuentosUsuarios",
    "RecuentosEventosPasarela",
    "EncuestaRead",
    "ContextoEncuestaRead",
    "RespuestaEncuestaRead",
    "ContactoPublico",
    "Red",
    "DatosTimuIn",
    "DatosTimuRead",
    "CarnetVerificadoRead",
    "MascotaVerificada",
    "SeccionVerificada",
    "AplicacionVerificada",
    "PendienteVerificado",
    "TipoAliada",
    "TelefonoAliada",
    "FranjaHorario",
    "DiaHorario",
    "ClinicaRead",
    "AliadoNombre",
    "HorarioEnPalabras",
    "ConvenioVigente",
    "AliadoParaRemitir",
    "AntesDeEliminar",
    "Eliminado",
    "AliadaPublica",
    "ContactoWeb",
    "ContactoRecibido",
    "ConvenioRead",
    "RemisionRead",
    "MascotaRemitida",
    "RemisionVistaAliada",
    "MascotaClinica",
    "CoberturaAliada",
    "MiClinica",
    "AtendidaAliada",
    "AtendidasAliada",
    "ReporteRead",
    "PromptRead",
    "CasoRead",
    "ConsultaRead",
    "MensajeRead",
    "FranjaRead",
    "RespuestaRead",
    "CampoCondicion",
    "ReglaRead",
    "OpcionRegla",
    "CampoEvento",
    "ParametroAccion",
    "AccionEvento",
    "PlanDeRegla",
    "EventoDeReglas",
    "BorradorRegla",
    "EnPalabras",
    "BajaRead",
    "ConfiguracionRead",
    "RemisionPortal",
    "ServicioPortalRead",
    "PreventivoPorAgendar",
    "PagoPortalRead",
    "InicioPago",
    "MedioPagoRead",
    "Recomendacion",
    "CambioPlanRead",
    "PeludoSolicitudRead",
    "BeneficioPublico",
    "AdicionalPublico",
    "PlanPublico",
    "InicioRegistro",
    "ReintentoRegistro",
    "EstadoAltaPeludo",
    "CotizacionAltaRead",
    "PeludoNuevoIn",
    "AltaIniciada",
    "AltaPeludoRead",
    "PeludoRegistroRead",
    "RegistroRead",
    "ResultadoRegistro",
    "CanalesPublicos",
    "ConexionCorreo",
    "ConexionWhatsApp",
    "LineaConexion",
]
# Nombres de schema repetidos entre modulos: se exponen con un nombre propio.
ALIAS = {
    # Lo que devuelve la API: al leerlo vienen todos sus campos.
    "HorarioAliada-Output": "HorarioAliada",
    "app__modules__clinica__router__SolicitudRead": "SolicitudVirtualRead",
    "app__modules__clinica__router__PlantillaRead": "PlantillaConsultaRead",
    "app__modules__afiliaciones__router__SolicitudRead": "SolicitudAfiliacionRead",
    "app__modules__comunicaciones__schemas__PlantillaRead": "PlantillaWhatsAppRead",
}
PRIMITIVOS = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "null": "null",
}


def tipo(prop: dict[str, Any]) -> str:
    if "$ref" in prop:
        nombre = prop["$ref"].split("/")[-1]
        return ALIAS.get(nombre, nombre)
    if "anyOf" in prop:
        return " | ".join(dict.fromkeys(tipo(p) for p in prop["anyOf"]))
    if "enum" in prop:
        return " | ".join(f"'{v}'" for v in prop["enum"])
    if "const" in prop:
        return f"'{prop['const']}'"
    t = prop.get("type")
    if t == "array":
        elemento = tipo(prop.get("items", {}))
        # Una union va entre parentesis: `'a' | 'b'[]` seria «'a' o una lista de 'b'».
        return f"({elemento})[]" if " | " in elemento else f"{elemento}[]"
    if t == "object":
        extra = prop.get("additionalProperties")
        return f"Record<string, {tipo(extra) if isinstance(extra, dict) and extra else 'unknown'}>"
    return PRIMITIVOS.get(str(t), "unknown")


def generar() -> str:
    schemas = app.openapi()["components"]["schemas"]
    lineas = [
        "// Generado por backend/scripts/generar_tipos_frontend.py desde el OpenAPI.",
        "// No editar a mano: si cambia un schema de Pydantic, se regenera en el mismo cambio.",
        "// Los decimales llegan como string en JSON; se formatean con lib/formato.ts.",
        "",
    ]
    for nombre in [*ESQUEMAS, *ALIAS]:
        esquema = schemas[nombre]
        expuesto = ALIAS.get(nombre, nombre)
        if "enum" in esquema:
            lineas += [f"export type {expuesto} = {tipo(esquema)}", ""]
            continue
        requeridos = set(esquema.get("required", []))
        lineas.append(f"export interface {expuesto} {{")
        for campo, prop in esquema.get("properties", {}).items():
            opcional = "" if campo in requeridos else "?"
            lineas.append(f"  {campo}{opcional}: {tipo(prop)}")
        lineas += ["}", ""]
    return "\n".join(lineas)


def _resolver(esquema: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in esquema:
        esquema = schemas[esquema["$ref"].split("/")[-1]]
    return esquema


def _valor(esquema: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    """Lo que se comprueba de un valor: sus valores posibles y su tipo, si son unos solos."""
    esquema = _resolver(esquema, schemas)
    if "anyOf" in esquema or "oneOf" in esquema:
        partes = [
            _valor(x, schemas)
            for x in esquema.get("anyOf", esquema.get("oneOf", []))
            if _resolver(x, schemas).get("type") != "null"
        ]
        if len(partes) == 1:
            return {**partes[0], "nulo": True}
        valores = [v for x in partes for v in x.get("valores", [])]
        if partes and all("valores" in x for x in partes):
            return {"valores": sorted(set(valores)), "nulo": True}
        return {}
    # Como llegan en JSON: `true`, no el `True` de Python.
    if "enum" in esquema:
        return {"valores": [v if isinstance(v, str) else json.dumps(v) for v in esquema["enum"]]}
    if "const" in esquema:
        v = esquema["const"]
        return {"valores": [v if isinstance(v, str) else json.dumps(v)]}
    t = esquema.get("type")
    if t == "array":
        return {"lista": True, **_valor(esquema.get("items", {}), schemas)}
    return {"tipo": t} if t in ("boolean", "integer", "number", "string", "object") else {}


def contrato() -> dict[str, Any]:
    """Por ruta y metodo: los parametros de consulta y el cuerpo JSON que la API admite."""
    spec = app.openapi()
    schemas = spec["components"]["schemas"]
    salida: dict[str, Any] = {}
    for ruta, operaciones in sorted(spec["paths"].items()):
        for metodo, op in sorted(operaciones.items()):
            consulta = {
                p["name"]: _valor(p.get("schema", {}), schemas)
                for p in op.get("parameters", [])
                if p["in"] == "query"
            }
            entrada: dict[str, Any] = {"consulta": consulta}
            contenido = op.get("requestBody", {}).get("content", {})
            if "application/json" in contenido:
                esquema = _resolver(contenido["application/json"]["schema"], schemas)
                props = esquema.get("properties")
                entrada["cuerpo"] = (
                    {
                        "campos": {k: _valor(v, schemas) for k, v in props.items()},
                        "obligatorios": sorted(esquema.get("required", [])),
                        "abierto": bool(esquema.get("additionalProperties")),
                    }
                    if props is not None
                    else {"abierto": True}
                )
            elif contenido:
                entrada["cuerpo"] = {"formulario": True}
            salida.setdefault(ruta, {})[metodo.upper()] = entrada
    return salida


def contrato_json() -> str:
    return json.dumps(contrato(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    DESTINO.write_text(generar(), encoding="utf-8")
    CONTRATO.write_text(contrato_json(), encoding="utf-8")
    print(f"Escrito {DESTINO} y {CONTRATO}")
