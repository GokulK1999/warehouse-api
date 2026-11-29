from django.urls import path

from .views import LoadView, LocationMapView, ShuttleView, UnloadView, DashboardView

urlpatterns = [
    path('locations/', LocationMapView.as_view()),
    path('locations/<str:code>/unload/', UnloadView.as_view()),
    path('pallets/load/', LoadView.as_view()),
    path('shuttle/', ShuttleView.as_view()),
    path('dashboard/', DashboardView.as_view()),
]