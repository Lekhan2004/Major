from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User

from documents.models import Document
from retrieval.hybrid_retrieval import HybridRetrieval


class RAGDebugAPIView(APIView):
    """
    Debug endpoint to inspect standard retrieval, HyDE retrieval, and final reranking.
    """

    def get(self, request):
        query = request.GET.get("q", "What is the Fundamental Theorem of Calculus?")
        request._full_data = {"query": query}
        return self.post(request)

    def post(self, request):
        query = request.data.get("query")
        n_results = int(request.data.get("n_results", 3))
        retrieval_mode = request.data.get("retrieval_mode")

        if not query:
            return Response(
                {"error": "Query is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.first()
        user_has_docs = Document.objects.filter(user=user, processed=True).exists()

        if not user_has_docs:
            return Response(
                {"error": "No processed documents found. Please process documents first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            retrieval = HybridRetrieval()
            final_results, trace = retrieval.retrieve_with_trace(
                query=query,
                n_results=n_results,
                use_hyde=True,
                retrieval_mode=retrieval_mode,
            )

            response_data = {
                "original_query": query,
                "hyde_hypothesis": trace["hyde_retrieval"]["input"],
                "standard_retrieval": trace["standard_retrieval"],
                "hyde_retrieval": trace["hyde_retrieval"],
                "final_merged": trace["final_merged"],
                "enriched_results": [
                    {
                        "chunk_id": chunk["chunk_id"],
                        "source": chunk.get("source_document", "Unknown"),
                        "retrieval_method": chunk.get("retrieval_method", ""),
                        "distance": chunk.get("distance", 0),
                        "text_preview": chunk.get("text", "")[:200],
                    }
                    for chunk in final_results
                ],
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
