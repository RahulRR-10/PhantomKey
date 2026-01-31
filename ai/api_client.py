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
            import httpx
        except ImportError as e:
            if "httpx" in str(e):
                raise ImportError(
                    "httpx package not installed.\n"
                    "Run: pip install httpx"
                )
            else:
                raise ImportError(
                    "openai package not installed.\n"
                    "Run: pip install openai"
                )
        
        # Create httpx client with timeout for better compatibility
        http_client = httpx.Client(timeout=self.timeout)
        async_http_client = httpx.AsyncClient(timeout=self.timeout)
        
        # Synchronous client
        self.client = AzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.endpoint,
            http_client=http_client
        )
        
        # Async client
        self.async_client = AsyncAzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.endpoint,
            http_client=async_http_client
        )
        
        print(f"[AIClient] Initialized Azure OpenAI client")
        print(f"  Endpoint: {self.endpoint}")
        print(f"  Deployment: {self.deployment}")
        print(f"  API Version: {self.api_version}")
    
    def _get_token_params(self) -> dict:
        """
        Get the appropriate token parameter for the model.
        Newer models (GPT-5.2, o1, etc.) use max_completion_tokens.
        Older models use max_tokens.
        
        Returns:
            Dictionary with either 'max_tokens' or 'max_completion_tokens'
        """
        # Check if this is a newer model that requires max_completion_tokens
        newer_models = ['gpt-5', 'o1', '2024-12-01-preview']
        deployment_lower = self.deployment.lower()
        
        uses_completion_tokens = any(model in deployment_lower for model in newer_models)
        
        if uses_completion_tokens:
            return {'max_completion_tokens': self.max_tokens}
        else:
            return {'max_tokens': self.max_tokens}
    
    def _get_model_params(self) -> dict:
        """
        Get all API parameters appropriate for the model.
        Newer models have different parameter requirements.
        
        Returns:
            Dictionary with all model-specific parameters
        """
        params = {}
        
        # Check if this is a newer model
        newer_models = ['gpt-5', 'o1', '2024-12-01-preview']
        deployment_lower = self.deployment.lower()
        is_newer_model = any(model in deployment_lower for model in newer_models)
        
        # Token parameter
        if is_newer_model:
            params['max_completion_tokens'] = self.max_tokens
            # Newer models only support temperature=1 (default), so don't include it
        else:
            params['max_tokens'] = self.max_tokens
            params['temperature'] = self.temperature
        
        return params
    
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
            model_params = self._get_model_params()
            response = self.client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                **model_params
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
            model_params = self._get_model_params()
            response = await self.async_client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                **model_params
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
            model_params = self._get_model_params()
            stream = await self.async_client.chat.completions.create(  # pyright: ignore
                model=self.deployment,
                messages=messages,  # type: ignore
                stream=True,
                **model_params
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
# AIClientDual Class (Two-Model Architecture)
# ============================================================

class AIClientDual:
    """
    Dual-LLM client: GPT-4o for vision extraction, GPT-5.2 Chat for code generation.
    
    This enables a two-stage pipeline:
    1. Stage 1 (4o): Analyze screenshots → Extract structured JSON
    2. Stage 2 (5.2): JSON context → Generate code
    
    Benefits:
    - Cost optimization (4o is cheaper for vision)
    - Better code quality (5.2 focuses on coding without image distraction)
    - Reduced context (5.2 gets clean JSON instead of massive image tokens)
    """
    
    def __init__(
        self,
        vision_endpoint: str = None,
        vision_api_key: str = None,
        vision_deployment: str = None,
        coding_endpoint: str = None,
        coding_api_key: str = None,
        coding_deployment: str = None,
        api_version: str = None,
        timeout: int = None
    ):
        """
        Initialize dual-LLM client with separate resources.
        
        Args:
            vision_endpoint: Azure endpoint for vision model (GPT-4o)
            vision_api_key: API key for vision resource
            vision_deployment: Deployment name for GPT-4o
            coding_endpoint: Azure endpoint for coding model (GPT-5.2 Chat)
            coding_api_key: API key for coding resource
            coding_deployment: Deployment name for GPT-5.2 Chat
            api_version: API version
            timeout: Request timeout in seconds
        """
        # Load config from environment
        config = get_config()
        
        # Vision model configuration
        self.vision_endpoint = vision_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT_VISION", config["endpoint"])
        self.vision_api_key = vision_api_key or os.getenv("AZURE_OPENAI_API_KEY_VISION", config["api_key"])
        self.vision_deployment = vision_deployment or os.getenv("AZURE_OPENAI_DEPLOYMENT_VISION", "gpt-4o")
        
        # Coding model configuration
        self.coding_endpoint = coding_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT_CODING", config["endpoint"])
        self.coding_api_key = coding_api_key or os.getenv("AZURE_OPENAI_API_KEY_CODING", config["api_key"])
        self.coding_deployment = coding_deployment or os.getenv("AZURE_OPENAI_DEPLOYMENT_CODING", "gpt-5.2-chat")
        self.coding_api_version = os.getenv("AZURE_OPENAI_API_VERSION_CODING", "2024-12-01-preview")
        
        # Shared settings
        self.api_version = api_version or config["api_version"]
        self.timeout = timeout or config["timeout"]
        
        # Validate configuration
        self._validate_config()
        
        # Initialize separate clients for each model
        try:
            from openai import AzureOpenAI
            import httpx
        except ImportError:
            raise ImportError("openai and httpx packages not installed. Run: pip install openai httpx")
        
        # Create HTTP client with timeout
        http_client = httpx.Client(timeout=self.timeout)
        
        # Vision client (GPT-4o)
        self.vision_client = AzureOpenAI(
            api_key=self.vision_api_key,
            api_version=self.api_version,
            azure_endpoint=self.vision_endpoint,
            http_client=http_client
        )
        
        # Coding client (GPT-5.2 Chat)
        self.coding_client = AzureOpenAI(
            api_key=self.coding_api_key,
            api_version=self.coding_api_version,
            azure_endpoint=self.coding_endpoint,
            http_client=http_client
        )
        
        print(f"[AIClientDual] Initialized dual-LLM client")
        print(f"  Vision: {self.vision_deployment} @ {self.vision_endpoint}")
        print(f"  Coding: {self.coding_deployment} @ {self.coding_endpoint}")
    
    def _validate_config(self):
        """Validate that all required configuration is present."""
        # Validate vision config
        if not self.vision_api_key or "your" in self.vision_api_key.lower():
            raise ValueError(
                "Vision model API key not configured.\n"
                "Set AZURE_OPENAI_API_KEY_VISION in .env file."
            )
        
        if not self.vision_endpoint or "your" in self.vision_endpoint.lower():
            raise ValueError(
                "Vision model endpoint not configured.\n"
                "Set AZURE_OPENAI_ENDPOINT_VISION in .env file."
            )
        
        # Validate coding config
        if not self.coding_api_key or "your" in self.coding_api_key.lower():
            raise ValueError(
                "Coding model API key not configured.\n"
                "Set AZURE_OPENAI_API_KEY_CODING in .env file."
            )
        
        if not self.coding_endpoint or "your" in self.coding_endpoint.lower():
            raise ValueError(
                "Coding model endpoint not configured.\n"
                "Set AZURE_OPENAI_ENDPOINT_CODING in .env file."
            )
    
    def extract_vision(self, messages: list[dict]) -> dict:
        """
        Stage 1: Extract structured context from screenshots using GPT-4o.
        
        Args:
            messages: Messages array with vision prompt + images
            
        Returns:
            Parsed JSON dictionary with cursor, visible_code, ide info, etc.
        """
        import json
        
        try:
            print(f"[AIClientDual] Stage 1: Vision extraction ({self.vision_deployment})...")
            
            response = self.vision_client.chat.completions.create(
                model=self.vision_deployment,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=4096
            )
            
            raw_json = response.choices[0].message.content
            vision_context = json.loads(raw_json)
            
            print(f"[AIClientDual] ✓ Vision extraction complete")
            print(f"  Platform: {vision_context.get('ide', {}).get('platform', 'unknown')}")
            print(f"  Mode: {vision_context.get('ide', {}).get('mode', 'unknown')}")
            print(f"  Cursor Line: {vision_context.get('cursor', {}).get('line', '?')}")
            
            return vision_context
            
        except json.JSONDecodeError as e:
            print(f"[AIClientDual] Error: Invalid JSON from vision model: {e}")
            print(f"Raw response: {raw_json[:500]}")
            raise
        except Exception as e:
            print(f"[AIClientDual] Error in vision extraction: {e}")
            raise
    
    def generate_code(self, messages: list[dict], sanitize: bool = True) -> str:
        """
        Stage 2: Generate code from structured context using GPT-5.2 Chat.
        
        Args:
            messages: Messages array with coding prompt + JSON context
            sanitize: Whether to clean the output
            
        Returns:
            Generated code string
        """
        try:
            print(f"[AIClientDual] Stage 2: Code generation ({self.coding_deployment})...")
            
            response = self.coding_client.chat.completions.create(
                model=self.coding_deployment,
                messages=messages,
                max_completion_tokens=4096
            )
            
            code = response.choices[0].message.content or ""
            
            print(f"[AIClientDual] ✓ Code generation complete ({len(code)} chars)")
            
            if sanitize:
                from utils.text_sanitizer import sanitize_code
                return sanitize_code(code)
            return code
            
        except Exception as e:
            print(f"[AIClientDual] Error in code generation: {e}")
            raise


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


def create_dual_client(**kwargs) -> AIClientDual:
    """
    Factory function to create an AIClientDual with optional overrides.
    
    Usage:
        # Use environment config
        client = create_dual_client()
        
        # Override deployments
        client = create_dual_client(
            vision_deployment="gpt-4o",
            coding_deployment="gpt-4-turbo"
        )
    """
    return AIClientDual(**kwargs)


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
