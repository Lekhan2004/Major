import re


class MetadataExtractor:
    """
    Extract metadata from document chunks
    """
    
    @staticmethod
    def extract_metadata(text, document):
        """
        Extract metadata from text chunk
        
        Args:
            text: Chunk text
            document: Document model instance
            
        Returns:
            dict: Metadata dictionary
        """
        metadata = {
            'source_document': document.title,
            'document_id': document.id,
            'file_type': document.file_type,
        }
        
        # Detect topic/subject
        metadata['topic'] = MetadataExtractor._detect_topic(text)
        
        # Detect content type
        metadata['content_type'] = MetadataExtractor._detect_content_type(text)
        
        # Detect if formulas present
        metadata['has_formulas'] = MetadataExtractor._has_formulas(text)
        
        # Extract formula count
        metadata['formula_count'] = MetadataExtractor._count_formulas(text)
        
        # Detect difficulty (simple heuristic)
        metadata['difficulty'] = MetadataExtractor._estimate_difficulty(text)
        
        return metadata
    
    @staticmethod
    def _detect_topic(text):
        """
        Detect mathematical topic from keywords
        """
        text_lower = text.lower()
        
        topics = {
            'arithmetic': ['total', 'altogether', 'how many', 'how much', 'price', 'cost', 'dollars', 'cents', 'hours', 'minutes', 'days', 'weeks', 'percent', 'times as many'],
            'calculus': ['derivative', 'integral', 'limit', 'differential', 'continuity'],
            'algebra': ['equation', 'polynomial', 'matrix', 'vector', 'linear'],
            'geometry': ['angle', 'triangle', 'circle', 'line', 'point', 'theorem'],
            'probability': ['probability', 'random', 'distribution', 'expectation'],
            'statistics': ['mean', 'median', 'variance', 'standard deviation'],
            'discrete': ['graph', 'tree', 'combinatorics', 'permutation'],
        }
        
        topic_scores = {}
        for topic, keywords in topics.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            if score > 0:
                topic_scores[topic] = score
        
        if topic_scores:
            return max(topic_scores, key=topic_scores.get)
        return 'general'
    
    @staticmethod
    def _detect_content_type(text):
        """
        Detect type of content
        """
        text_lower = text.lower()
        
        if any(word in text_lower for word in ['question', 'problem']) and any(word in text_lower for word in ['answer', 'solution', 'step']):
            return 'question_answer'
        elif any(word in text_lower for word in ['question', 'problem']):
            return 'question'
        elif any(word in text_lower for word in ['answer', 'solution']):
            return 'solution'
        elif any(word in text_lower for word in ['theorem', 'lemma', 'corollary', 'proposition']):
            return 'theorem'
        elif 'definition' in text_lower:
            return 'definition'
        elif 'proof' in text_lower:
            return 'proof'
        elif 'example' in text_lower or 'exercise' in text_lower:
            return 'example'
        else:
            return 'explanation'
    
    @staticmethod
    def _has_formulas(text):
        """
        Detect if text contains mathematical formulas
        """
        # LaTeX patterns
        latex_patterns = [
            r'\$.*?\$',  # Inline math
            r'\$\$.*?\$\$',  # Display math
            r'\\begin\{equation\}',
            r'\\frac\{',
            r'\\int',
            r'\\sum',
        ]
        
        for pattern in latex_patterns:
            if re.search(pattern, text):
                return True
        
        # Also check for common math symbols
        math_symbols = ['∫', '∑', '∏', '√', '∞', '≤', '≥', '≠', '∈', '⊂']
        return any(symbol in text for symbol in math_symbols)
    
    @staticmethod
    def _count_formulas(text):
        """
        Count approximate number of formulas
        """
        # Count LaTeX inline formulas
        inline_count = len(re.findall(r'\$[^\$]+\$', text))
        
        # Count display formulas
        display_count = len(re.findall(r'\$\$[^\$]+\$\$', text))
        
        # Count equation environments
        equation_count = len(re.findall(r'\\begin\{equation\}', text))
        
        return inline_count + display_count + equation_count
    
    @staticmethod
    def _estimate_difficulty(text):
        """
        Estimate difficulty level (beginner, intermediate, advanced)
        """
        # Simple heuristic based on vocabulary and formula density
        
        advanced_keywords = [
            'riemann', 'manifold', 'topology', 'hilbert', 'banach',
            'measure', 'lebesgue', 'fourier', 'laplace', 'eigenvalue'
        ]
        
        text_lower = text.lower()
        advanced_count = sum(1 for word in advanced_keywords if word in text_lower)
        
        formula_density = MetadataExtractor._count_formulas(text) / max(len(text.split()), 1)
        
        if advanced_count >= 2 or formula_density > 0.1:
            return 'advanced'
        elif advanced_count >= 1 or formula_density > 0.05:
            return 'intermediate'
        else:
            return 'beginner'
