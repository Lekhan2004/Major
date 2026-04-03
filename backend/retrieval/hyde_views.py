from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from retrieval.hybrid_retrieval import HybridRetrieval


class TestHyDERetrievalAPIView(APIView):
    """
    Test HyDE retrieval functionality
    """
    
    def post(self, request):
        query = request.data.get('query')
        n_results = request.data.get('n_results', 3)
        use_hyde = request.data.get('use_hyde', True)
        retrieval_mode = request.data.get('retrieval_mode')
        
        if not query:
            return Response(
                {"error": "Query is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            retrieval = HybridRetrieval()
            results = retrieval.retrieve_with_metadata(
                query=query,
                n_results=n_results,
                use_hyde=use_hyde,
                retrieval_mode=retrieval_mode,
            )
            
            # Format response
            formatted_results = []
            for result in results:
                formatted_results.append({
                    'text_preview': result['text'][:300] + '...' if len(result['text']) > 300 else result['text'],
                    'source_document': result.get('source_document', 'Unknown'),
                    'metadata': result.get('metadata', {}),
                    'relevance_score': 1 - result['distance'],  # Convert distance to score
                    'retrieval_method': result.get('retrieval_method', 'unknown')
                })
            
            return Response(
                {
                    'query': query,
                    'use_hyde': use_hyde,
                    'retrieval_mode': retrieval_mode or 'auto',
                    'results_count': len(formatted_results),
                    'results': formatted_results
                },
                status=status.HTTP_200_OK
            )
            
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
