"""
app/services/groq_service.py
Groq AI Service with Chunking and Embedding Support
"""

from groq import Groq
from typing import List, Dict, Any, Optional
import tiktoken
from app.core.config import settings


class GroqService:
    def __init__(self):
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL
        self.whisper_model = settings.GROQ_WHISPER_MODEL
        self.max_tokens = settings.MAX_TOKENS
        self.temperature = settings.TEMPERATURE
        
        # Initialize tokenizer for chunking
        try:
            self.encoder = tiktoken.encoding_for_model("gpt-3.5-turbo")
        except:
            self.encoder = tiktoken.get_encoding("cl100k_base")
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.encoder.encode(text))
    
    def chunk_text(self, text: str, max_chunk_tokens: int = 2000, overlap: int = 200) -> List[str]:
        """
        Chunk text into smaller pieces with overlap to prevent context loss
        """
        tokens = self.encoder.encode(text)
        chunks = []
        
        start = 0
        while start < len(tokens):
            # Get chunk
            end = start + max_chunk_tokens
            chunk_tokens = tokens[start:end]
            
            # Decode back to text
            chunk_text = self.encoder.decode(chunk_tokens)
            chunks.append(chunk_text)
            
            # Move start position with overlap
            start = end - overlap
            
            if start >= len(tokens):
                break
        
        return chunks
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Send chat completion request to Groq
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
            )
            return response.choices[0].message.content
        except Exception as e:
            raise Exception(f"Groq API error: {str(e)}")
    
    async def chat_with_chunking(
        self,
        system_prompt: str,
        user_content: str,
        context: Optional[str] = None
    ) -> str:
        """
        Handle large content by chunking and processing iteratively
        """
        # If content is small enough, process directly
        total_tokens = self.count_tokens(system_prompt + user_content + (context or ""))
        
        if total_tokens < self.max_tokens - 1000:  # Reserve 1000 tokens for response
            messages = [
                {"role": "system", "content": system_prompt}
            ]
            if context:
                messages.append({"role": "user", "content": f"Context: {context}"})
            messages.append({"role": "user", "content": user_content})
            
            return await self.chat_completion(messages)
        
        # Chunk the context if it's too large
        if context:
            context_chunks = self.chunk_text(context, max_chunk_tokens=1500)
            
            # Process each chunk and accumulate insights
            accumulated_insights = []
            
            for i, chunk in enumerate(context_chunks):
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Analyze this part ({i+1}/{len(context_chunks)}): {chunk}"},
                    {"role": "user", "content": user_content}
                ]
                
                chunk_result = await self.chat_completion(messages, max_tokens=1000)
                accumulated_insights.append(chunk_result)
            
            # Final synthesis
            synthesis_prompt = f"""Based on the following analyses, provide a comprehensive final response to: {user_content}

Analyses:
{chr(10).join([f"{i+1}. {insight}" for i, insight in enumerate(accumulated_insights)])}

Provide a synthesized, coherent response."""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": synthesis_prompt}
            ]
            
            return await self.chat_completion(messages)
        
        return await self.chat_completion([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ])
    
    async def transcribe_audio(self, audio_file_path: str) -> str:
        """
        Transcribe audio using Whisper
        """
        try:
            with open(audio_file_path, "rb") as file:
                transcription = self.client.audio.transcriptions.create(
                    file=(audio_file_path, file.read()),
                    model=self.whisper_model,
                    response_format="text"
                )
            return transcription
        except Exception as e:
            raise Exception(f"Audio transcription error: {str(e)}")
    
    async def generate_structured_response(
        self,
        prompt: str,
        schema_description: str
    ) -> Dict[str, Any]:
        """
        Generate structured JSON response
        """
        system_prompt = f"""You are a helpful AI assistant. Respond ONLY with valid JSON following this schema:
{schema_description}

Do not include any markdown formatting, code blocks, or explanatory text. Only return the JSON object."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]
        
        response = await self.chat_completion(messages, temperature=0.3)
        
        # Clean response
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()
        
        # Parse JSON
        import json
        try:
            return json.loads(response)
        except json.JSONDecodeError as e:
            raise Exception(f"Failed to parse JSON response: {str(e)}\nResponse: {response}")
    
    async def stream_completion(self, messages: List[Dict[str, str]]):
        """
        Stream chat completion responses
        """
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise Exception(f"Groq streaming error: {str(e)}")


# Global instance
groq_service = GroqService()