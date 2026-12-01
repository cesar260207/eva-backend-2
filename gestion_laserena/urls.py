"""Rutas del proyecto.

No se publica Django Admin: toda la administración se hace desde las pantallas propias
(mantenedores, perfiles y auditoría en delegaciones_app). La recuperación de contraseña usa las
vistas de django.contrib.auth con plantillas propias en templates/registration/.
"""
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.urls import include, path

from delegaciones_app.cuentas import CambiarContrasena, FormularioIngreso, RestablecerContrasena, SolicitarRecuperacion

urlpatterns = [
    path('', include('delegaciones_app.urls')),
    path('gestion/', include('gestion_app.urls')),
    path('beneficiarios/', include('beneficiarios_app.urls')),
    # Evaluación Sumativa 4: API RESTful con JWT y Swagger (docs/API_REST.md).
    path('api/', include('api.urls')),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html', redirect_authenticated_user=True, authentication_form=FormularioIngreso), name='login'),
    path('cuenta/cambiar-contrasena/', CambiarContrasena.as_view(), name='cambiar_contrasena'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    # Recuperación de contraseña: solicitud -> correo con enlace y token -> nueva contraseña -> confirmación.
    path('recuperar/', SolicitarRecuperacion.as_view(), name='password_reset'),
    path('recuperar/enviado/', auth_views.PasswordResetDoneView.as_view(extra_context={'minutos': settings.PASSWORD_RESET_TIMEOUT // 60}), name='password_reset_done'),
    path('recuperar/<uidb64>/<token>/', RestablecerContrasena.as_view(), name='password_reset_confirm'),
    path('recuperar/listo/', auth_views.PasswordResetCompleteView.as_view(), name='password_reset_complete'),
]

# MEDIA_ROOT no se publica, tampoco con DEBUG=True: las evidencias contienen datos personales y solo se abren
# por la vista evidencia_archivo, que verifica sesión y permisos (RNF-017).
