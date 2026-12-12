"""Rutas de la API RESTful (versión 1), de los tokens JWT y de la documentación Swagger/OpenAPI."""
from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from .actividades import ActividadViewSet, CatalogoViewSet, ItemMedibleViewSet
from .autenticacion import ObtenerToken, RenovarToken, RevocarToken, VerificarToken
from .cuenta import MiCuenta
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
    path('v1/', include(router.urls)),
]

# La documentación interactiva describe todos los endpoints. En producción se puede ocultar con API_DOCS_PUBLICAS=False
# en el .env (responde 404): la app móvil no la necesita y así se reduce la información expuesta.
if settings.API_DOCS_PUBLICAS:
    urlpatterns += [
        path('schema/', SpectacularAPIView.as_view(), name='api_schema'),
        path('docs/', SpectacularSwaggerView.as_view(url_name='api_schema'), name='api_docs'),
        path('redoc/', SpectacularRedocView.as_view(url_name='api_schema'), name='api_redoc'),
    ]
