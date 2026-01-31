"""
Style Summarizer

Analyzes user's writing samples to extract style characteristics.
Works locally without external API calls.
"""

import re
import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from collections import Counter


@dataclass
class WritingStyleProfile:
    """Extracted writing style characteristics."""
    
    # Tone classification
    tone: str = "neutral"  # formal, casual, friendly, professional
    tone_confidence: float = 0.5
    
    # Sentence structure
    avg_sentence_length: float = 15.0
    avg_word_length: float = 5.0
    sentence_length_variance: float = 5.0
    
    # Common patterns
    common_greetings: List[str] = field(default_factory=list)
    common_closings: List[str] = field(default_factory=list)
    frequent_phrases: List[str] = field(default_factory=list)
    
    # Style markers
    use_contractions: bool = True
    use_emojis: bool = False
    use_exclamations: bool = False
    formality_score: float = 0.5  # 0 = very casual, 1 = very formal
    
    # Vocabulary
    vocabulary_level: str = "standard"  # simple, standard, advanced
    unique_word_ratio: float = 0.0
    
    # Signature/closing
    signature: Optional[str] = None
    
    def to_prompt_context(self) -> str:
        """Convert style profile to prompt context string."""
        lines = [
            f"Writing Style Analysis:",
            f"- Tone: {self.tone}",
            f"- Formality: {'High' if self.formality_score > 0.6 else 'Medium' if self.formality_score > 0.3 else 'Low'}",
            f"- Average sentence length: {self.avg_sentence_length:.0f} words",
            f"- Uses contractions: {'Yes' if self.use_contractions else 'No'}",
            f"- Uses emojis: {'Yes' if self.use_emojis else 'No'}",
        ]
        
        if self.common_greetings:
            lines.append(f"- Common greetings: {', '.join(self.common_greetings[:3])}")
        
        if self.common_closings:
            lines.append(f"- Common closings: {', '.join(self.common_closings[:3])}")
        
        if self.signature:
            lines.append(f"- Signature: {self.signature}")
        
        return "\n".join(lines)


class StyleSummarizer:
    """
    Analyzes writing samples to extract style characteristics.
    
    Uses local heuristics without external API calls.
    """
    
    # Common greeting patterns
    GREETING_PATTERNS = [
        r"^(hi|hello|hey|dear|good morning|good afternoon|good evening)[,!\s]",
        r"^(hope this|hope you|i hope)",
    ]
    
    # Common closing patterns  
    CLOSING_PATTERNS = [
        r"(best|regards|sincerely|thanks|thank you|cheers|warm regards|best wishes)[,.\s]*$",
        r"(talk soon|looking forward|let me know)[,.\s]*$",
    ]
    
    # Contraction patterns
    CONTRACTIONS = [
        "i'm", "i've", "i'll", "i'd",
        "you're", "you've", "you'll", "you'd",
        "we're", "we've", "we'll", "we'd",
        "they're", "they've", "they'll", "they'd",
        "it's", "that's", "there's", "here's",
        "can't", "won't", "don't", "doesn't", "didn't",
        "isn't", "aren't", "wasn't", "weren't",
        "haven't", "hasn't", "hadn't",
        "couldn't", "wouldn't", "shouldn't",
    ]
    
    # Formal indicators
    FORMAL_INDICATORS = [
        "pursuant", "hereby", "regarding", "concerning",
        "kindly", "please be advised", "per our conversation",
        "as discussed", "at your earliest convenience",
        "do not hesitate", "should you have any questions",
    ]
    
    # Casual indicators
    CASUAL_INDICATORS = [
        "gonna", "wanna", "gotta", "kinda", "sorta",
        "yeah", "yep", "nope", "cool", "awesome",
        "btw", "fyi", "asap", "lol", "haha",
    ]
    
    def __init__(self):
        self.samples: List[str] = []
    
    def add_sample(self, text: str):
        """Add a writing sample for analysis."""
        if len(text.strip()) >= 50:  # Minimum useful length
            self.samples.append(text.strip())
    
    def load_samples_from_files(self, file_paths: List[str]) -> int:
        """
        Load writing samples from files.
        
        Args:
            file_paths: List of file paths to load
            
        Returns:
            Number of samples successfully loaded
        """
        loaded = 0
        for path in file_paths:
            try:
                if os.path.exists(path):
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self.add_sample(content)
                        loaded += 1
            except Exception as e:
                print(f"Could not load {path}: {e}")
        
        return loaded
    
    def _extract_sentences(self, text: str) -> List[str]:
        """Extract sentences from text."""
        # Simple sentence splitting
        sentences = re.split(r'[.!?]+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _extract_words(self, text: str) -> List[str]:
        """Extract words from text."""
        words = re.findall(r'\b[a-zA-Z]+\b', text.lower())
        return words
    
    def _detect_greetings(self, text: str) -> List[str]:
        """Detect greeting patterns in text."""
        greetings = []
        lines = text.lower().split('\n')
        
        for line in lines[:5]:  # Check first 5 lines
            line = line.strip()
            for pattern in self.GREETING_PATTERNS:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    greetings.append(match.group(0).strip())
        
        return greetings
    
    def _detect_closings(self, text: str) -> List[str]:
        """Detect closing patterns in text."""
        closings = []
        lines = text.lower().split('\n')
        
        for line in lines[-10:]:  # Check last 10 lines
            line = line.strip()
            for pattern in self.CLOSING_PATTERNS:
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    closings.append(match.group(0).strip())
        
        return closings
    
    def _detect_signature(self, text: str) -> Optional[str]:
        """Detect email signature."""
        lines = text.split('\n')
        
        # Look for common signature markers
        for i, line in enumerate(lines):
            if any(marker in line.lower() for marker in ['--', '___', '---', 'best,', 'regards,']):
                # Return everything after the marker
                signature_lines = lines[i+1:i+5]  # Next few lines
                signature = '\n'.join(l.strip() for l in signature_lines if l.strip())
                if signature:
                    return signature
        
        return None
    
    def _calculate_formality(self, text: str) -> float:
        """Calculate formality score (0-1)."""
        text_lower = text.lower()
        
        formal_count = sum(1 for ind in self.FORMAL_INDICATORS if ind in text_lower)
        casual_count = sum(1 for ind in self.CASUAL_INDICATORS if ind in text_lower)
        
        # Check for contractions (more casual)
        contraction_count = sum(1 for c in self.CONTRACTIONS if c in text_lower)
        
        # Check for emoji
        emoji_pattern = re.compile(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF]')
        emoji_count = len(emoji_pattern.findall(text))
        
        # Calculate score
        formal_score = formal_count * 2
        casual_score = casual_count * 2 + contraction_count * 0.5 + emoji_count * 1
        
        total = formal_score + casual_score
        if total == 0:
            return 0.5  # Neutral
        
        return formal_score / total
    
    def _detect_tone(self, text: str, formality: float) -> tuple:
        """Detect overall tone."""
        text_lower = text.lower()
        
        # Check for friendliness indicators
        friendly_words = ['appreciate', 'wonderful', 'great', 'happy', 'excited', 'glad', 'love']
        friendly_count = sum(1 for w in friendly_words if w in text_lower)
        
        # Determine tone
        if formality > 0.7:
            tone = "formal"
        elif formality > 0.5:
            tone = "professional"
        elif friendly_count > 2 or formality < 0.3:
            tone = "friendly"
        else:
            tone = "casual"
        
        confidence = min(0.9, 0.5 + abs(formality - 0.5))
        
        return tone, confidence
    
    def analyze(self) -> WritingStyleProfile:
        """
        Analyze all samples and create a style profile.
        
        Returns:
            WritingStyleProfile with extracted characteristics
        """
        if not self.samples:
            return WritingStyleProfile()
        
        # Combine samples for analysis
        combined_text = "\n\n".join(self.samples)
        
        # Extract basic metrics
        sentences = self._extract_sentences(combined_text)
        words = self._extract_words(combined_text)
        
        # Calculate averages
        avg_sentence_length = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
        avg_word_length = sum(len(w) for w in words) / max(len(words), 1)
        
        sentence_lengths = [len(s.split()) for s in sentences]
        if len(sentence_lengths) > 1:
            mean = sum(sentence_lengths) / len(sentence_lengths)
            variance = sum((x - mean) ** 2 for x in sentence_lengths) / len(sentence_lengths)
        else:
            variance = 5.0
        
        # Detect patterns
        all_greetings = []
        all_closings = []
        signatures = []
        
        for sample in self.samples:
            all_greetings.extend(self._detect_greetings(sample))
            all_closings.extend(self._detect_closings(sample))
            sig = self._detect_signature(sample)
            if sig:
                signatures.append(sig)
        
        # Most common patterns
        common_greetings = [g for g, _ in Counter(all_greetings).most_common(3)]
        common_closings = [c for c, _ in Counter(all_closings).most_common(3)]
        signature = signatures[0] if signatures else None
        
        # Calculate formality and tone
        formality = self._calculate_formality(combined_text)
        tone, tone_confidence = self._detect_tone(combined_text, formality)
        
        # Check for contractions and emoji
        use_contractions = any(c in combined_text.lower() for c in self.CONTRACTIONS)
        emoji_pattern = re.compile(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF]')
        use_emojis = bool(emoji_pattern.search(combined_text))
        use_exclamations = combined_text.count('!') > len(sentences) * 0.2
        
        # Unique word ratio
        unique_word_ratio = len(set(words)) / max(len(words), 1)
        
        # Vocabulary level
        avg_word_len = avg_word_length
        if avg_word_len > 6:
            vocabulary_level = "advanced"
        elif avg_word_len > 4.5:
            vocabulary_level = "standard"
        else:
            vocabulary_level = "simple"
        
        return WritingStyleProfile(
            tone=tone,
            tone_confidence=tone_confidence,
            avg_sentence_length=avg_sentence_length,
            avg_word_length=avg_word_length,
            sentence_length_variance=variance,
            common_greetings=common_greetings,
            common_closings=common_closings,
            use_contractions=use_contractions,
            use_emojis=use_emojis,
            use_exclamations=use_exclamations,
            formality_score=formality,
            vocabulary_level=vocabulary_level,
            unique_word_ratio=unique_word_ratio,
            signature=signature,
        )


def summarize_writing_style(samples: List[str]) -> WritingStyleProfile:
    """
    Convenience function to analyze writing samples.
    
    Args:
        samples: List of writing sample strings
        
    Returns:
        WritingStyleProfile with extracted characteristics
    """
    summarizer = StyleSummarizer()
    for sample in samples:
        summarizer.add_sample(sample)
    return summarizer.analyze()


# For testing
if __name__ == "__main__":
    # Test with sample emails
    sample1 = """
    Hi John,
    
    Thanks for reaching out! I'd love to discuss the project further.
    
    I think we could really make something great here. Let me know when
    you're free to chat - I'm pretty flexible this week.
    
    Looking forward to it! 
    
    Best,
    Sarah
    """
    
    sample2 = """
    Hey team,
    
    Quick update - we've finished the first phase and everything's looking good.
    I'll send the detailed report tomorrow, but wanted to give you a heads up.
    
    Any questions, just ping me!
    
    Cheers,
    Sarah
    """
    
    profile = summarize_writing_style([sample1, sample2])
    
    print("=" * 50)
    print("Writing Style Analysis Results")
    print("=" * 50)
    print(profile.to_prompt_context())
