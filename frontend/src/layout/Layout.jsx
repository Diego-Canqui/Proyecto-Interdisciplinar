import { useEffect, useState } from "react";
import { NavLink, Link, Outlet, useNavigate } from "react-router-dom";
import { logout, obtenerPerfil } from "../features/identidad/api.js";

// Mapa rol → enlace = tabla de la guía §6 (D1). «Usuarios» y «Gestión de reputación»
// solo para los roles de gestión.
const ROLES_GESTION = ["GESTOR_ALMACEN", "ADMINISTRADOR_SISTEMA"];

const ENLACES = [
  { a: "/recursos", texto: "Recursos" },
  { a: "/reservas", texto: "Mis Reservas", soloSolicitante: true },
  { a: "/historial", texto: "Mis Préstamos", soloSolicitante: true },
  { a: "/reputacion", texto: "Mi Reputación", soloSolicitante: true },
  { a: "/ventanilla", texto: "Ventanilla", soloGestion: true },
  { a: "/gestion-reputacion", texto: "Alumnos", soloGestion: true },
  { a: "/usuarios", texto: "Usuarios", soloGestion: true },
];

const INFO_ROL = [
  { codigo: "ADMINISTRADOR_SISTEMA", etiqueta: "Admin", variante: "admin" },
  { codigo: "GESTOR_ALMACEN", etiqueta: "Gestor", variante: "gestor" },
  { codigo: "DOCENTE", etiqueta: "Docente", variante: "docente" },
  { codigo: "PERSONAL_ADMINISTRATIVO", etiqueta: "Administrativo", variante: "administrativo" },
  { codigo: "ESTUDIANTE", etiqueta: "Estudiante", variante: "estudiante" },
];

/**
 * Lee los datos de sesión del JWT guardado en localStorage, sin dependencias externas (D5).
 * Es una noción de presentación: no valida la firma ni la expiración.
 * @returns {{ sub: string, nombre: string, correo: string, roles: string[] }}
 */
function leerSesionToken() {
  try {
    const token = localStorage.getItem("token");
    if (!token) return { sub: "", nombre: "", correo: "", roles: [] };
    const payload = token.split(".")[1];
    if (!payload) return { sub: "", nombre: "", correo: "", roles: [] };
    const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
    const relleno = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const bytes = Uint8Array.from(atob(relleno), (c) => c.charCodeAt(0));
    const datos = JSON.parse(new TextDecoder().decode(bytes));
    return {
      sub: typeof datos.sub === "string" ? datos.sub : "",
      nombre: typeof datos.nombre === "string" ? datos.nombre : "",
      correo: typeof datos.correo === "string" ? datos.correo : "",
      roles: Array.isArray(datos.roles) ? datos.roles : [],
    };
  } catch {
    return { sub: "", nombre: "", correo: "", roles: [] };
  }
}

function obtenerRolPrincipal(roles) {
  for (const item of INFO_ROL) {
    if (roles.includes(item.codigo)) return item;
  }
  return { codigo: "", etiqueta: "Usuario", variante: "estudiante" };
}

function obtenerIniciales(nombre, correo) {
  const fuente = (nombre || correo || "?").trim();
  const partes = fuente.split(/\s+/).filter(Boolean);
  if (partes.length >= 2) {
    return `${partes[0][0]}${partes[1][0]}`.toUpperCase();
  }
  return fuente.slice(0, 2).toUpperCase();
}

const PREPOSICIONES = new Set(["de", "del", "la", "las", "los", "da", "do", "y"]);

function formatearNombreCorto(nombre, correo) {
  const limpio = (nombre || "").trim();
  if (!limpio) return (correo || "").split("@")[0] || "Usuario";
  const partes = limpio.split(/\s+/);
  if (partes.length <= 1) return limpio;
  if (PREPOSICIONES.has(partes[1].toLowerCase())) {
    return partes[0];
  }
  return `${partes[0]} ${partes[1]}`;
}

/**
 * Esqueleto común de la interfaz: barra superior con la navegación y área de contenido
 * donde se renderiza la página activa. El estado de la barra se deriva del token.
 * @returns {JSX.Element} Layout con la navbar y el área de contenido
 */
export default function Layout() {
  const navigate = useNavigate();
  const sesion = leerSesionToken();
  const { roles } = sesion;
  const haySesion = roles.length > 0; // RF-03
  const esGestion = roles.some((rol) => ROLES_GESTION.includes(rol));
  const enlaces = ENLACES.filter(
    (e) => (!e.soloGestion || esGestion) && (!e.soloSolicitante || !esGestion)
  ); // RF-02

  // Fallback para tokens emitidos antes de incluir `nombre` y `correo` en el JWT.
  const [perfilFallback, setPerfilFallback] = useState(null);

  useEffect(() => {
    if (!haySesion || sesion.nombre) {
      setPerfilFallback(null);
      return;
    }
    let activo = true;
    obtenerPerfil()
      .then((perfil) => {
        if (activo && perfil) setPerfilFallback(perfil);
      })
      .catch(() => {});
    return () => {
      activo = false;
    };
  }, [haySesion, sesion.sub, sesion.nombre]);

  const nombreUsuario = sesion.nombre || perfilFallback?.nombre || "";
  const correoUsuario = sesion.correo || perfilFallback?.correo || "";
  const rolPrincipal = obtenerRolPrincipal(roles);
  const nombreCorto = formatearNombreCorto(nombreUsuario, correoUsuario);
  const iniciales = obtenerIniciales(nombreUsuario, correoUsuario);
  const tituloUsuario = [nombreUsuario || nombreCorto, correoUsuario, rolPrincipal.etiqueta]
    .filter(Boolean)
    .join(" · ");

  const cerrarSesion = async () => {
    try {
      await logout();
    } catch {
      // Un fallo de red o un 4xx/5xx no impide el cierre en el cliente (RF-05)
    } finally {
      localStorage.removeItem("token");
      setPerfilFallback(null);
      navigate("/login");
    }
  };

  return (
    <>
      <header className="navbar">
        <div className="navbar__contenido contenedor">
          <span className="navbar__marca">Préstamos de Recursos</span>
          {haySesion ? (
            <>
              <nav className="navbar__enlaces" aria-label="Navegación principal">
                {enlaces.map(({ a, texto }) => (
                  <NavLink
                    key={a}
                    to={a}
                    className={({ isActive }) =>
                      isActive ? "navbar__enlace navbar__enlace--activo" : "navbar__enlace"
                    }
                  >
                    {texto}
                  </NavLink>
                ))}
              </nav>
              <div className="navbar__sesion">
                <div
                  className="navbar__usuario"
                  title={tituloUsuario}
                  aria-label={`Sesión activa: ${tituloUsuario}`}
                >
                  <span
                    className={`navbar__avatar navbar__avatar--${rolPrincipal.variante}`}
                    aria-hidden="true"
                  >
                    {iniciales}
                  </span>
                  <span className="navbar__usuario-datos">
                    <span className="navbar__usuario-nombre">{nombreCorto}</span>
                    <span className={`navbar__rol navbar__rol--${rolPrincipal.variante}`}>
                      {rolPrincipal.etiqueta}
                    </span>
                  </span>
                </div>
                <button type="button" className="boton boton--fantasma" onClick={cerrarSesion}>
                  Cerrar sesión
                </button>
              </div>
            </>
          ) : (
            <nav className="navbar__enlaces" aria-label="Navegación principal">
              <Link className="navbar__enlace" to="/login">
                Iniciar sesión
              </Link>
              <Link className="navbar__enlace" to="/registro">
                Registrarse
              </Link>
            </nav>
          )}
        </div>
      </header>
      <main className="contenedor pagina">
        <Outlet />
      </main>
    </>
  );
}
