# Frontend Design — ComunicateISP

**Fecha:** 2026-06-04
**Estado:** Aprobado

---

## Contexto

El backend de ComunicateISP expone una API REST bajo `/api/v1` con autenticación JWT multi-tenant. Se necesita un frontend que consuma esa API y permita a dos tipos de usuarios (superadmin y admin de empresa) gestionar empresas, nodos, OLTs/ONUs y aprovisionamiento MikroTik desde una interfaz web.

---

## Stack

| Capa | Tecnología |
|---|---|
| Framework | React 18 + TypeScript |
| Bundler | Vite |
| UI Components | Ant Design |
| Routing | React Router v6 |
| Data fetching | TanStack Query v5 |
| HTTP client | Axios |
| Estado global (auth) | Zustand |
| Testing | Vitest + Testing Library + MSW |

---

## Ubicación en el repo

`frontend/` dentro del mismo repositorio que el backend (monorepo). El frontend se sirve estático en producción; en desarrollo, `vite.config.ts` proxea `/api` a `http://localhost:8000`.

---

## Estructura de directorios

```
frontend/
├── src/
│   ├── api/
│   │   ├── client.ts          # Axios instance + interceptor JWT + logout en 401
│   │   ├── auth.ts            # login()
│   │   ├── empresas.ts        # listar, crear, obtener, actualizar, eliminar
│   │   ├── nodos.ts           # listar, crear, obtener, actualizar, eliminar
│   │   ├── olts.ts            # CRUD OLTs + autorizar/desautorizar ONUs + descubrir
│   │   └── mikrotik.ts        # provisionar, desprovisionar
│   ├── hooks/
│   │   ├── useEmpresas.ts     # useEmpresas, useCreateEmpresa, useUpdateEmpresa, useDeleteEmpresa
│   │   ├── useNodos.ts
│   │   ├── useOLTs.ts         # useOLTs, useONUs, useAutorizarONU, useDescubrirONUs
│   │   └── useMikrotik.ts     # useProvisionarCliente, useDesrovisionarCliente
│   ├── components/
│   │   ├── StatusBadge.tsx    # Badge de color para estado ONU / activo
│   │   ├── PageHeader.tsx     # Título + breadcrumb + botón acción primaria
│   │   └── ConfirmModal.tsx   # Modal de confirmación para acciones destructivas
│   ├── pages/
│   │   ├── login/
│   │   │   └── LoginPage.tsx
│   │   ├── dashboard/
│   │   │   └── DashboardPage.tsx
│   │   ├── empresas/
│   │   │   ├── EmpresasPage.tsx
│   │   │   └── EmpresaDrawer.tsx
│   │   ├── nodos/
│   │   │   ├── NodosPage.tsx
│   │   │   └── NodoDrawer.tsx
│   │   ├── olts/
│   │   │   ├── OLTsPage.tsx
│   │   │   ├── OLTDrawer.tsx
│   │   │   ├── ONUsTable.tsx
│   │   │   └── DescubrirONUsModal.tsx
│   │   └── mikrotik/
│   │       └── MikroTikPage.tsx
│   ├── layouts/
│   │   └── MainLayout.tsx     # Sidebar + Header + <Outlet />
│   ├── router/
│   │   └── index.tsx          # Rutas + ProtectedRoute + RoleGuard
│   ├── store/
│   │   └── auth.ts            # Zustand: token, payload (role, empresa_id, sub), setToken, logout
│   └── main.tsx
├── index.html
├── vite.config.ts
├── tsconfig.json
└── package.json
```

---

## Autenticación y estado de sesión

- El token JWT se guarda en `localStorage` bajo la clave `isp_token`.
- Zustand carga el token al inicializar (`persist` middleware) y lo decodifica con `jwt-decode` para leer `role`, `empresa_id` y `sub`.
- El interceptor de respuesta de Axios detecta HTTP 401 → llama a `logout()` de Zustand → redirige a `/login`.
- No se implementa refresh token en el MVP; expiración de 8h (hereda del backend).

---

## Routing y acceso por rol

```
/login                  → público (redirige a /dashboard si ya autenticado)
/                       → redirige a /dashboard
/dashboard              → superadmin + admin (contenido diferenciado por rol)
/empresas               → solo superadmin
/empresas/:id           → solo superadmin
/nodos                  → solo admin/operador
/olts                   → solo admin/operador
/olts/:id/onus          → solo admin/operador
/mikrotik               → solo admin/operador
```

`ProtectedRoute`: redirige a `/login` si no hay token válido.
`RoleGuard`: muestra página 403 inline si el rol no tiene acceso a esa ruta.
El sidebar se renderiza dinámicamente: superadmin ve "Empresas", admin ve "Nodos / OLTs / MikroTik". Ambos ven "Dashboard".

---

## Pantallas

### Login
- Formulario centrado: campos email + password.
- `POST /api/v1/auth/login` → guarda token → redirige según rol.
- Error inline si credenciales inválidas.

### Dashboard
- **Superadmin:** tarjetas — total empresas activas, total nodos, total ONUs por estado.
- **Admin:** tarjetas — nodos de su empresa, ONUs autorizadas vs descubiertas, tabla de últimas ONUs provisionadas.
- Datos via TanStack Query; skeletons mientras cargan.

### Empresas *(superadmin)*
- Tabla: nombre, slug, NIT, activa (badge), max_clientes, acciones (editar/eliminar).
- Drawer lateral: formulario crear/editar con validación.
- `ConfirmModal` antes de eliminar.

### Nodos *(admin)*
- Tabla: nombre, tipo (badge: mikrotik/olt/mixto), IP de gestión, activo.
- Drawer crear/editar; campos MikroTik (usuario, password, puerto, SSL) visibles solo cuando tipo ≠ "olt".
- `ConfirmModal` antes de eliminar.

### OLTs *(admin)*
- Tabs: "Configuraciones OLT" y "ONUs".
- **Configuraciones:** tabla con marca, IP, puerto, protocolo; drawer crear/editar.
- **ONUs:** tabla filtrada por OLT seleccionada; columnas serial, frame/slot/pon, estado (badge color), rx_power_dbm. Botones "Autorizar" / "Desautorizar" por fila con confirmación.
- Botón "Descubrir ONUs": llama `GET /olts/{id}/onus/descubiertas`, muestra modal con lista; el usuario selecciona cuáles autorizar y completa el formulario de autorización.

### MikroTik *(admin)*
- Formulario de aprovisionamiento: select de nodo, username PPPoE, password, perfil, max_limit (upload/download).
- Sección de desprovisionar: input username → busca y elimina secret + queue.
- Feedback con `notification.success/error` de Ant Design.

---

## Data fetching — patrón TanStack Query

Cada módulo expone hooks en `src/hooks/`. Patrón uniforme:

```typescript
// Lista
useNodos()             → useQuery(['nodos'], api.nodos.listar)

// Detalle
useNodo(id)            → useQuery(['nodos', id], () => api.nodos.obtener(id))

// Mutaciones — invalidan el query de lista en onSuccess
useCreateNodo()        → useMutation(api.nodos.crear,    { onSuccess: invalidate('nodos') })
useUpdateNodo()        → useMutation(api.nodos.actualizar)
useDeleteNodo()        → useMutation(api.nodos.eliminar, { onSuccess: invalidate('nodos') })
```

Formularios en drawers usan `Form.setFields` de Ant Design para mapear errores 422 del backend a los campos correspondientes.

---

## Manejo de errores

| Código | Comportamiento |
|---|---|
| 401 | Interceptor Axios → logout + redirect /login |
| 403 | `notification.error` con mensaje del backend |
| 404 | `notification.error` "Recurso no encontrado" |
| 422 | Errores mapeados a campos del formulario |
| 500 | `notification.error` "Error del servidor" |

---

## Testing

- **Vitest + Testing Library:** componentes críticos — LoginPage, formularios de provisioning, ProtectedRoute/RoleGuard.
- **MSW:** mockea los endpoints de la API en tests sin levantar el backend.
- **Cobertura MVP:** flujo de autenticación completo, acciones destructivas (eliminar empresa, desautorizar ONU), y provisioning MikroTik.

---

## Configuración Vite (desarrollo)

```typescript
// vite.config.ts
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    }
  }
}
```

---

## Fuera de scope del MVP

- Internacionalización (i18n)
- Modo oscuro
- Refresh token automático
- Notificaciones en tiempo real (WebSocket)
- Exportación de reportes a PDF/Excel
