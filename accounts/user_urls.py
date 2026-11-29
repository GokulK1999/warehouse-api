from django.urls import path

from .views import UserDetailView, UserListCreateView, UserPasswordView

urlpatterns = [
    path('', UserListCreateView.as_view()),
    path('<int:pk>/', UserDetailView.as_view()),
    path('<int:pk>/password/', UserPasswordView.as_view()),
]