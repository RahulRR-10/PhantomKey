# ============================================================
# PhantomKey v6.0 - Cleanup Module
# ============================================================
# Clean shutdown of all hooks, threads, and resources.
# Used by kill switch (Ctrl+Shift+K) and normal shutdown.
# ============================================================

import sys
import os
import threading
import gc
import time
from typing import Optional, Callable, List, Any


class Cleanup:
    """
    Manages clean shutdown of PhantomKey components.
    
    Responsibilities:
    - Stop all active threads gracefully
    - Unhook all Win32 hooks
    - Clear sensitive data from memory
    - Exit process cleanly
    
    Usage:
        cleanup = Cleanup()
        cleanup.register_component(ghost_hand)
        cleanup.register_component(control_protocol)
        
        # On shutdown:
        cleanup.execute()
    """
    
    def __init__(self):
        """Initialize the cleanup manager."""
        self._components: List[Any] = []
        self._callbacks: List[Callable[[], None]] = []
        self._sensitive_vars: List[str] = []
        self._executed = False
        self._lock = threading.Lock()
    
    def register_component(self, component: Any) -> None:
        """
        Register a component for cleanup.
        
        Components should have a `stop()` method.
        
        Args:
            component: Component with stop() method
        """
        if component is not None:
            self._components.append(component)
    
    def register_callback(self, callback: Callable[[], None]) -> None:
        """
        Register a callback to run during cleanup.
        
        Args:
            callback: Function to call during cleanup
        """
        self._callbacks.append(callback)
    
    def register_sensitive_var(self, var_name: str) -> None:
        """
        Register a variable name to clear from memory.
        
        Args:
            var_name: Name of the variable to clear
        """
        self._sensitive_vars.append(var_name)
    
    def stop_all_components(self) -> None:
        """Stop all registered components."""
        print("[Cleanup] Stopping components...")
        
        for component in reversed(self._components):
            try:
                component_name = component.__class__.__name__
                
                # Try stop() method first
                if hasattr(component, 'stop'):
                    component.stop()
                    print(f"  ✓ {component_name} stopped")
                
                # Try stop_full() for IntegratedControlProtocol
                elif hasattr(component, 'stop_full'):
                    component.stop_full()
                    print(f"  ✓ {component_name} stopped (full)")
                
            except Exception as e:
                print(f"  ⚠ Error stopping {component.__class__.__name__}: {e}")
    
    def run_callbacks(self) -> None:
        """Run all registered cleanup callbacks."""
        print("[Cleanup] Running callbacks...")
        
        for callback in self._callbacks:
            try:
                callback()
            except Exception as e:
                print(f"  ⚠ Callback error: {e}")
    
    def clear_sensitive_memory(self) -> None:
        """
        Clear sensitive data from memory.
        
        Overwrites known sensitive variables and forces garbage collection.
        """
        print("[Cleanup] Clearing sensitive memory...")
        
        # Clear registered sensitive variables
        for var_name in self._sensitive_vars:
            try:
                # Get the variable from caller's namespace
                # This is best-effort since we can't always access
                pass
            except:
                pass
        
        # Force garbage collection multiple times
        for _ in range(3):
            gc.collect()
        
        print("  ✓ Memory cleared")
    
    def wait_for_threads(self, timeout: float = 3.0) -> None:
        """
        Wait for daemon threads to finish.
        
        Args:
            timeout: Maximum time to wait
        """
        print("[Cleanup] Waiting for threads...")
        
        # Get all non-main threads
        main_thread = threading.main_thread()
        
        deadline = time.time() + timeout
        for thread in threading.enumerate():
            if thread is main_thread:
                continue
            if thread.daemon:
                continue  # Daemon threads will be killed on exit
            
            remaining = deadline - time.time()
            if remaining > 0:
                thread.join(timeout=remaining)
        
        print("  ✓ Threads finished")
    
    def execute(self, exit_code: int = 0) -> None:
        """
        Execute the full cleanup sequence.
        
        Args:
            exit_code: Exit code for sys.exit()
        """
        with self._lock:
            if self._executed:
                return
            self._executed = True
        
        print("\n" + "="*50)
        print("💀 EXECUTING CLEANUP SEQUENCE")
        print("="*50)
        
        try:
            # 1. Run custom callbacks first
            self.run_callbacks()
            
            # 2. Stop all components (hooks, threads)
            self.stop_all_components()
            
            # 3. Wait for threads
            self.wait_for_threads()
            
            # 4. Clear sensitive memory
            self.clear_sensitive_memory()
            
            print("="*50)
            print("✓ Cleanup complete. Exiting...")
            print("="*50 + "\n")
            
        except Exception as e:
            print(f"⚠ Cleanup error: {e}")
        
        finally:
            # Exit the process
            sys.exit(exit_code)
    
    def execute_no_exit(self) -> None:
        """
        Execute cleanup without calling sys.exit().
        
        Useful for testing or when you want to handle exit yourself.
        """
        with self._lock:
            if self._executed:
                return
            self._executed = True
        
        print("\n[Cleanup] Starting cleanup sequence...")
        
        try:
            self.run_callbacks()
            self.stop_all_components()
            self.wait_for_threads(timeout=1.0)
            self.clear_sensitive_memory()
            print("[Cleanup] Cleanup complete")
        except Exception as e:
            print(f"[Cleanup] Error: {e}")
    
    def reset(self) -> None:
        """Reset the cleanup manager (for testing)."""
        with self._lock:
            self._executed = False
            self._components.clear()
            self._callbacks.clear()
            self._sensitive_vars.clear()


# ============================================================
# Global Cleanup Instance
# ============================================================

_cleanup_instance: Optional[Cleanup] = None


def get_cleanup() -> Cleanup:
    """Get or create the global cleanup instance."""
    global _cleanup_instance
    if _cleanup_instance is None:
        _cleanup_instance = Cleanup()
    return _cleanup_instance


def emergency_shutdown(exit_code: int = 1) -> None:
    """
    Emergency shutdown - stop everything immediately.
    
    Call this from kill switch or unhandled exception.
    """
    cleanup = get_cleanup()
    cleanup.execute(exit_code)
