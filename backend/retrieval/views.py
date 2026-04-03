from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404

from documents.models import Document, DocumentChunk
from documents.serializers import DocumentSerializer
from retrieval.document_processor import DocumentProcessor


class ProcessDocumentAPIView(APIView):
    """
    Process an uploaded document (parse, chunk, extract metadata)
    """
    
    def post(self, request, document_id):
        # TEMP: using first user (auth later)
        user = User.objects.first()
        
        # Get document
        document = get_object_or_404(Document, id=document_id, user=user)
        
        # Check if already processed
        if document.processed:
            return Response(
                {
                    "message": "Document already processed",
                    "chunk_count": document.chunk_count
                },
                status=status.HTTP_200_OK
            )
        
        # Process document
        processor = DocumentProcessor()
        result = processor.process_document(document_id)
        
        if result['success']:
            return Response(
                {
                    "message": "Document processed successfully",
                    "document_id": result['document_id'],
                    "document_title": result['document_title'],
                    "chunks_created": result['chunks_created'],
                    "total_text_length": result['total_text_length'],
                    "embeddings_generated": result.get('embeddings_generated', 0),
                    "vector_store_size": result.get('vector_store_size', 0)
                },
                status=status.HTTP_200_OK
            )
        else:
            return Response(
                {"error": result['error']},
                status=status.HTTP_400_BAD_REQUEST
            )


class GetChunksAPIView(APIView):
    """
    Get all chunks for a document (for debugging/testing)
    """
    
    def get(self, request, document_id):
        # TEMP: using first user (auth later)
        user = User.objects.first()
        
        # Get document
        document = get_object_or_404(Document, id=document_id, user=user)
        
        # Get chunks
        chunks = DocumentChunk.objects.filter(document=document).order_by('chunk_index')
        
        chunk_data = []
        for chunk in chunks:
            chunk_data.append({
                'chunk_index': chunk.chunk_index,
                'text_preview': chunk.text_content[:200] + '...' if len(chunk.text_content) > 200 else chunk.text_content,
                'text_length': len(chunk.text_content),
                'metadata': chunk.metadata,
                'embedding_id': chunk.embedding_id
            })
        
        return Response(
            {
                'document_id': document.id,
                'document_title': document.title,
                'chunk_count': len(chunk_data),
                'chunks': chunk_data
            },
            status=status.HTTP_200_OK
        )
