from django.urls import path
from .views import ProcessDocumentAPIView, GetChunksAPIView
from .vector_views import VectorSearchAPIView, VectorStoreStatsAPIView
from .hyde_views import TestHyDERetrievalAPIView
from .rag_debug_views import RAGDebugAPIView

urlpatterns = [
    path("documents/<int:document_id>/process/", ProcessDocumentAPIView.as_view(), name="process-document"),
    path("documents/<int:document_id>/chunks/", GetChunksAPIView.as_view(), name="get-chunks"),
    path("vector/search/", VectorSearchAPIView.as_view(), name="vector-search"),
    path("vector/stats/", VectorStoreStatsAPIView.as_view(), name="vector-stats"),
    path("hyde/test/", TestHyDERetrievalAPIView.as_view(), name="test-hyde"),
    path("rag/debug/", RAGDebugAPIView.as_view(), name="rag-debug"),
]
