"""Rutas de la API RESTful (versión 1), de los tokens JWT y de la documentación Swagger/OpenAPI."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.routers import DefaultRouter

from .actividades import ActividadViewSet, CatalogoViewSet, ItemMedibleViewSet
from .autenticacion import ObtenerToken, RenovarToken, RevocarToken, VerificarToken
from .cuenta import MiCuenta
from .jwt import AutenticacionJWT
from .movil import ArchivoDeEvidencia, EvidenciasDeActividad, FormularioActividad
from .personas import AusenciaViewSet, FuncionarioViewSet, PeriodoViewSet
from .territorio import DelegacionViewSet, HitoViewSet, TerritorioViewSet
from .tubo import OrganizacionViewSet, TareaViewSet, VecinoViewSet

router = DefaultRouter(trailing_slash=True)
router.include_root_view = False
# Integrante 1
router.register('catalogo', CatalogoViewSet, basename='catalogo')
router.register('items', ItemMedibleViewSet, basename='item')
router.register('actividades', ActividadViewSet, basename='actividad')
# Integrante 2
router.register('vecinos', VecinoViewSet, basename='vecino')
router.register('organizaciones', OrganizacionViewSet, basename='organizacion')
router.register('tareas', TareaViewSet, basename='tarea')
# Integrante 3
router.register('delegaciones', DelegacionViewSet, basename='delegacion')
router.register('territorios', TerritorioViewSet, basename='territorio')
router.register('hitos', HitoViewSet, basename='hito')
# Integrante 4
router.register('funcionarios', FuncionarioViewSet, basename='funcionario')
router.register('periodos', PeriodoViewSet, basename='periodo')
router.register('ausencias', AusenciaViewSet, basename='ausencia')

urlpatterns = [
    path('token/', ObtenerToken.as_view(), name='api_token'),
    path('token/refresh/', RenovarToken.as_view(), name='api_token_refresh'),
    path('token/verify/', VerificarToken.as_view(), name='api_token_verify'),
    path('token/logout/', RevocarToken.as_view(), name='api_token_logout'),
    path('v1/yo/', MiCuenta.as_view(), name='api_mi_cuenta'),
    # App móvil: van antes del router para que /actividades/{id}/evidencias/ no lo tome el ViewSet.
    path('v1/formulario-actividad/', FormularioActividad.as_view(), name='api_formulario_actividad'),
    path('v1/actividades/<int:pk>/evidencias/', EvidenciasDeActividad.as_view(), name='api_evidencias_actividad'),
    path('v1/evidencias/<str:codigo>/archivo/', ArchivoDeEvidencia.as_view(), name='api_evidencia_archivo'),
    path('v1/', include(router.urls)),
]

# La documentación (Swagger, ReDoc y el esquema OpenAPI) exige una sesión: la página pide iniciar sesión en la web
# (o un token JWT, para el esquema). Un visitante anónimo no ve las rutas. API_DOCS=False la oculta del todo (404).
if settings.API_DOCS:
    acceso = {'authentication_classes': [SessionAuthentication, AutenticacionJWT], 'permission_classes': [IsAuthenticated]}
    urlpatterns += [
        path('schema/', SpectacularAPIView.as_view(**acceso), name='api_schema'),
        path('docs/', login_required(SpectacularSwaggerView.as_view(url_name='api_schema', **acceso)), name='api_docs'),
        path('redoc/', login_required(SpectacularRedocView.as_view(url_name='api_schema', **acceso)), name='api_redoc'),
    ]
