# Propiedad: Asociación Civil Castillo de Chancay
# Ruc: 20601172420
# Desarrollado por: David Coragua
# Versión: V1.0

from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "panel"
urlpatterns = [
    path("admin", RedirectView.as_view(url="/admin/")),
    path("admin/", views.inicio, name="inicio"),
    path("admin/login", views.pagina_login, name="login"),
    path("admin/caida", views.caida),
    path("admin/sw.js", views.service_worker),
    path("admin/api/login", views.login),
    path("admin/api/login-totp", views.login_totp),
    path("admin/api/logout", views.logout),
    path("admin/api/yo", views.yo),
    path("admin/api/mi-clave", views.mi_clave),
    path("admin/api/dashboard", views.dashboard),
    path("admin/api/clientes", views.clientes),
    path("admin/api/clientes/<int:cid>", views.cliente),
    path("admin/api/antenas", views.antenas),
    path("admin/api/auditoria", views.auditoria),
    path("admin/api/usuarios", views.lista_usuarios),
    path("admin/api/usuarios/<int:uid>", views.usuario),
    path("admin/exportar.xlsx", views.exportar),
    path("redes/api/v1/erp/tablero", views.tablero_erp),   # la ruta que usa el ERP para cada sistema
]
