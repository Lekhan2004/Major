from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from retrieval.vector_store import VectorStore
from retrieval.embeddings import EmbeddingsService


class VectorSearchAPIView(APIView):
    """
    Test vector search functionality
    """
    
    def post(self, request):
        query = request.data.get('query')
        n_results = int(request.data.get('n_results', 5))
        
        if not query:
            return Response(
                {"error": "Query is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Generate query embedding
            embeddings = EmbeddingsService()
            query_embedding = embeddings.embed_query(query)
            
            # Search vector store
            vector_store = VectorStore()
            results = vector_store.search(query_embedding, n_results=n_results)
            
            # Format results
            search_results = []
            for i in range(len(results['ids'][0])):
                search_results.append({
                    'chunk_id': results['ids'][0][i],
                    'text': results['documents'][0][i][:300] + '...' if len(results['documents'][0][i]) > 300 else results['documents'][0][i],
                    'metadata': results['metadatas'][0][i],
                    'distance': results['distances'][0][i]
                })
            
            return Response(
                {
                    'query': query,
                    'results_count': len(search_results),
                    'results': search_results
                },
                status=status.HTTP_200_OK
            )
            
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VectorStoreStatsAPIView(APIView):
    """
    Get vector store statistics
    """
    
    def get(self, request):
        try:
            vector_store = VectorStore()
            total_chunks = vector_store.count_chunks()
            
            return Response(
                {
                    'total_chunks': total_chunks,
                    'collection_name': vector_store.collection_name,
                    'status': 'active'
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
