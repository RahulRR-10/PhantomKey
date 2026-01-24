# ============================================================
# PhantomKey v6.0 - Azure OpenAI API Client Module
# ============================================================
# Client for Azure OpenAI API with vision support.
# Handles both synchronous and asynchronous requests.
# ============================================================

import os
import sys
from typing import Optional, Callable, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.text_sanitizer import sanitize_code

# Try to load dotenv
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("[AIClient] Warning: python-dotenv not installed. Using environment variables directly.")


# ============================================================
# Configuration from Environment
# ============================================================

def get_config() -> dict:
    """Load Azure OpenAI configuration from environment variables."""
    return {
        # Azure OpenAI settings
        "endpoint": os.getenv("AZURE_OPENAI_ENDPOINT", ""),
        "api_key": os.getenv("AZURE_OPENAI_API_KEY", ""),
        "deployment": os.getenv("AZURE_OPENAI_DEPLOYMENT", ""),
        "api_version": os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
        
        # Common settings
        "max_tokens": int(os.getenv("MAX_TOKENS", "4096")),
        "temperature": float(os.getenv("TEMPERATURE", "0.1")),
        "timeout": int(os.getenv("API_TIMEOUT", "60")),
    }


# ============================================================
# AIClient Class
# ============================================================

class AIClient:
    """
    Azure OpenAI client for code generation with vision support.
    
    Usage:
        # Auto-configure from environment (.env file)
        client = AIClient()
        
        # Or explicit configuration
        client = AIClient(
            api_key="...",
            endpoint="https://your-resource.openai.azure.com/",
            deployment_name="gpt-4o"
        )
        
        # Generate code (synchronous)
        code = client.generate_sync(messages)
        
        # Generate code (async)
        code = await client.generate(messages)
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        deployment_name: Optional[str] = None,
        api_version: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        timeout: Optional[int] = None
    ):
        """
        Initialize the Azure OpenAI client.
        
        Args:
            api_key: Azure API key (from env if None)
            endpoint: Azure endpoint URL (e.g., https://your-resource.openai.azure.com/)
            deployment_name: Azure deployment name (what you named your model deployment)
            api_version: Azure API version (2024-02-15-preview or later for vision)
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0.0-1.0)
            timeout: Request timeout in seconds
        """
        # Load config from environment
        config = get_config()
        
        # Set parameters (explicit args override env)
        self.endpoint = endpoint or config["endpoint"]
        self.api_key = api_key or config["api_key"]
        self.deployment = deployment_name or config["deployment"]
        self.api_version = api_version or config["api_version"]
        self.max_tokens = max_tokens or config["max_tokens"]
        self.temperature = temperature or config["temperature"]
        self.timeout = timeout or config["timeout"]
        
        # Validate configuration
        self._validate_config()
        
        # Initialize clients
        self._init_clients()
    
    def _validate_config(self):
        """Validate that all required configuration is present."""
        if not self.api_key or "your" in self.api_key.lower():
            raise ValueError(
                "Azure API key not configured.\n"
                "Set AZURE_OPENAI_API_KEY in .env file.\n"
                "Get it from: Azure Portal > Your OpenAI Resource > Keys and Endpoint"
            )
        
        if not self.endpoint or "your" in self.endpoint.lower():
            raise ValueError(
                "Azure endpoint not configured.\n"
                "Set AZURE_OPENAI_ENDPOINT in .env file.\n"
                "Example: https://your-resource-name.openai.azure.com/"
            )
        
        if not self.deployment or "your" in self.deployment.lower():
            raise ValueError(
                "Azure deployment name not configured.\n"
                "Set AZURE_OPENAI_DEPLOYMENT in .env file.\n"
                "This is the name you gave when deploying the model in Azure AI Studio."
            )
    
    def _init_clients(self):
        """Initialize Azure OpenAI clients."""
        try:
            from openai import AzureOpenAI, AsyncAzureOpenAI
        except ImportError:
            raise ImportError(
                "openai package not installed.\n"
                "Run: pip install openai"
            )
        
        # Synchronous client
        self.client = AzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.endpoint,
            timeout=self.timeout
        )
        
        # Async client
        self.async_client = AsyncAzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.endpoint,
            timeout=self.timeout
        )
        
        print(f"[AIClient] Initialized Azure OpenAI client")
        print(f"  Endpoint: {self.endpoint}")
        print(f"  Deployment: {self.deployment}")
        print(f"  API Version: {self.api_version}")
    
    def generate_sync(self, messages: Any, sanitize: bool = True) -> str:
        """
        Synchronous code generation.
        
        Args:
            messages: Messages array (from PromptBuilder)
            sanitize: Whether to clean the output (remove markdown, etc.)
            
        Returns:
            Generated code string
        """
        try:
            response = self.client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                max_tokens=self.max_tokens,
                temperature=self.temperature
            )
            
            raw_output = response.choices[0].message.content or ""
            
            if sanitize:
                return sanitize_code(raw_output)
            return raw_output
            
        except Exception as e:
            print(f"[AIClient] Error in generate_sync: {e}")
            raise
    
    async def generate(self, messages: Any, sanitize: bool = True) -> str:
        """
        Asynchronous code generation.
        
        Args:
            messages: Messages array (from PromptBuilder)
            sanitize: Whether to clean the output (remove markdown, etc.)
            
        Returns:
            Generated code string
        """
        try:
            response = await self.async_client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                max_tokens=self.max_tokens,
                temperature=self.temperature
            )
            
            raw_output = response.choices[0].message.content or ""
            
            if sanitize:
                return sanitize_code(raw_output)
            return raw_output
            
        except Exception as e:
            print(f"[AIClient] Error in generate: {e}")
            raise
    
    async def generate_stream(self, messages: Any, on_chunk: Optional[Callable] = None):
        """
        Streaming code generation (for real-time typing effect).
        
        Args:
            messages: Messages array
            on_chunk: Callback function called with each chunk
            
        Yields:
            Code chunks as they arrive
        """
        try:
            stream = await self.async_client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    
                    if on_chunk:
                        on_chunk(content)
                    
                    yield content
            
        except Exception as e:
            print(f"[AIClient] Error in generate_stream: {e}")
            raise
    
    def test_connection(self) -> bool:
        """
        Test the API connection with a simple request.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            messages = [
                {"role": "system", "content": "You are a test assistant."},
                {"role": "user", "content": "Say 'OK' and nothing else."}
            ]
            
            response = self.client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                max_tokens=10,
                temperature=0
            )
            
            result = response.choices[0].message.content
            print(f"[AIClient] Connection test successful. Response: {result}")
            return True
            
        except Exception as e:
            print(f"[AIClient] Connection test failed: {e}")
            return False


# ============================================================
# Factory Function
# ============================================================

def create_client(**kwargs) -> AIClient:
    """
    Factory function to create an AIClient with optional overrides.
    
    Usage:
        # Use environment config
        client = create_client()
        
        # Override specific settings
        client = create_client(temperature=0.2)
    """
    return AIClient(**kwargs)


# ============================================================
# Quick Test
# ============================================================

if __name__ == "__main__":
    print("Testing Azure OpenAI Client...")
    print("=" * 50)
    
    try:
        client = AIClient()
        
        print("\nRunning connection test...")
        if client.test_connection():
            print("✓ API connection successful!")
        else:
            print("✗ API connection failed!")
            
    except Exception as e:
        print(f"✗ Failed to initialize client: {e}")
        print("\nMake sure you have configured your .env file:")
        print("  AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/")
        print("  AZURE_OPENAI_API_KEY=your-key-here")
        print("  AZURE_OPENAI_DEPLOYMENT=your-deployment-name")
