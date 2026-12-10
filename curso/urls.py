from django.urls import path

from . import views

app_name = 'curso'

urlpatterns = [
    path('', views.index, name='index'),
    path('<int:disciplina_id>/situacao/', views.mudar_situacao, name='situacao'),
    path('planejador/', views.planejador, name='planejador'),
    path('planejador/limite/', views.planejar_limite, name='planejar_limite'),
    path('planejador/soltar/', views.soltar_ajustes, name='soltar_ajustes'),
    path('planejador/escolher/', views.escolher_vaga, name='escolher_vaga'),
    path('planejador/intensivo/', views.transversal_no_intensivo, name='transversal_intensivo'),
    path('planejador/<int:disciplina_id>/', views.ajustar_planejada, name='ajustar_planejada'),
]
