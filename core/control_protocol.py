# ============================================================
# PhantomKey v6.0 - Control Protocol
# ============================================================
# Orchestrates all hotkeys and the main deployment pipeline.
# Coordinates GhostHand, StealthPerception, ContextBrain,
# HotkeyManager, and TouchInterrupt.
# ============================================================

import asyncio
import threading
import time
from typing import Optional, Callable, Any
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import MOD_ALT, MOD_CONTROL, MOD_SHIFT, VK_C, VK_D, VK_K, VK_OEM_4, VK_OEM_5, VK_OEM_6
from core.hotkey_manager import HotkeyManager
from core.touch_interrupt import TouchInterrupt


class ControlProtocol:
    """
    Orchestrates the PhantomKey control system.
    
    Responsibilities:
    - Hotkey management (Ctrl+Alt+[, Ctrl+Alt+], Ctrl+Shift+K)
    - Mouse click detection for interrupts
    - Deployment pipeline coordination
    - Component lifecycle management
    
    Control Flow:
    1. Ctrl+Alt+[ → Capture screenshot, add to evidence stack
    2. Ctrl+Alt+] → Pause GhostHand, process evidence with AI, load solution
    3. Mouse Click → Pause GhostHand for manual typing
    4. Ctrl+Alt+] (after click) → Resume with new/existing solution
    5. Ctrl+Shift+K → Kill switch, stop everything
    
    Usage:
        protocol = ControlProtocol()
        protocol.set_capture_handler(my_capture_func)
        protocol.set_deploy_handler(my_deploy_func)
        protocol.set_kill_handler(my_kill_func)
        protocol.set_interrupt_handler(my_interrupt_func)
        protocol.start()
        # ... later ...
        protocol.stop()
    """
    
    def __init__(self):
        """Initialize the control protocol."""
        # Components
        self.hotkey_manager = HotkeyManager()
        self.touch_interrupt: Optional[TouchInterrupt] = None
        
        # Callbacks for external handlers
        self._on_capture: Optional[Callable[[], None]] = None
        self._on_deploy: Optional[Callable[[], None]] = None
        self._on_kill: Optional[Callable[[], None]] = None
        self._on_interrupt: Optional[Callable[[], None]] = None
        self._on_error_correct: Optional[Callable[[], None]] = None
        
        # State
        self._running = False
        self._deploying = False
        self._deploy_lock = threading.Lock()
    
    def set_capture_handler(self, handler: Callable[[], None]) -> None:
        """
        Set the handler for Ctrl+Alt+[ (capture evidence).
        
        Args:
            handler: Function to call when Ctrl+Alt+[ is pressed
        """
        self._on_capture = handler
    
    def set_deploy_handler(self, handler: Callable[[], None]) -> None:
        """
        Set the handler for Ctrl+Alt+] (deploy solution).
        
        Args:
            handler: Function to call when Ctrl+Alt+] is pressed
        """
        self._on_deploy = handler
    
    def set_kill_handler(self, handler: Callable[[], None]) -> None:
        """
        Set the handler for Ctrl+Shift+K (kill switch).
        
        Args:
            handler: Function to call when kill switch is pressed
        """
        self._on_kill = handler
    
    def set_interrupt_handler(self, handler: Callable[[], None]) -> None:
        """
        Set the handler for mouse click interrupts.
        
        Args:
            handler: Function to call when mouse click is detected
        """
        self._on_interrupt = handler
    
    def set_error_correct_handler(self, handler: Callable[[], None]) -> None:
        """
        Set the handler for Ctrl+Alt+\\ (error correction).
        
        Args:
            handler: Function to call when Ctrl+Alt+\\ is pressed
        """
        self._on_error_correct = handler
    
    def start(self) -> bool:
        """
        Start the control protocol (hotkeys and mouse monitor).
        
        Returns:
            True if started successfully
        """
        if self._running:
            return False
        
        # Register hotkeys
        self.hotkey_manager.register(
            HotkeyManager.HOTKEY_ADD_EVIDENCE,
            MOD_CONTROL | MOD_ALT,
            VK_OEM_4,  # '[' key
            self._handle_capture
        )
        
        self.hotkey_manager.register(
            HotkeyManager.HOTKEY_DEPLOY,
            MOD_CONTROL | MOD_ALT,
            VK_OEM_6,  # ']' key
            self._handle_deploy
        )
        
        self.hotkey_manager.register(
            HotkeyManager.HOTKEY_KILL,
            MOD_CONTROL | MOD_SHIFT,
            VK_K,
            self._handle_kill
        )
        
        self.hotkey_manager.register(
            HotkeyManager.HOTKEY_ERROR_CORRECT,
            MOD_CONTROL | MOD_ALT,
            VK_OEM_5,  # '\\' key
            self._handle_error_correct
        )
        
        # Start hotkey manager
        if not self.hotkey_manager.start():
            print("⚠ Failed to start hotkey manager")
            return False
        
        # Start touch interrupt monitor
        self.touch_interrupt = TouchInterrupt(on_click=self._handle_interrupt)
        if not self.touch_interrupt.start():
            print("⚠ Failed to start touch interrupt monitor")
            # Continue anyway - hotkeys still work
        
        self._running = True
        print("✓ Control Protocol active")
        return True
    
    def stop(self) -> None:
        """Stop the control protocol."""
        if not self._running:
            return
        
        self._running = False
        
        # Stop touch interrupt
        if self.touch_interrupt is not None:
            self.touch_interrupt.stop()
            self.touch_interrupt = None
        
        # Stop hotkey manager
        self.hotkey_manager.stop()
        
        print("✓ Control Protocol stopped")
    
    def reset_interrupt(self) -> None:
        """Reset the mouse interrupt flag to detect new clicks."""
        if self.touch_interrupt is not None:
            self.touch_interrupt.reset()
    
    def is_interrupted(self) -> bool:
        """Check if a mouse click interrupt was detected."""
        if self.touch_interrupt is not None:
            return self.touch_interrupt.is_interrupted()
        return False
    
    def is_deploying(self) -> bool:
        """Check if a deployment is currently in progress."""
        with self._deploy_lock:
            return self._deploying
    
    def _handle_capture(self) -> None:
        """Internal handler for Ctrl+Alt+[ (capture evidence)."""
        print("📸 Ctrl+Alt+[: Capturing evidence...")
        
        if self._on_capture is not None:
            try:
                self._on_capture()
            except Exception as e:
                print(f"⚠ Error in capture handler: {e}")
    
    def _handle_deploy(self) -> None:
        """Internal handler for Ctrl+Alt+] (deploy solution)."""
        # Prevent concurrent deployments
        with self._deploy_lock:
            if self._deploying:
                print("⚠ Deployment already in progress, please wait...")
                return
            self._deploying = True
        
        print("🚀 Ctrl+Alt+]: Deploying solution...")
        
        try:
            # Reset interrupt flag so we can detect new clicks
            self.reset_interrupt()
            
            if self._on_deploy is not None:
                self._on_deploy()
        except Exception as e:
            print(f"⚠ Error in deploy handler: {e}")
        finally:
            with self._deploy_lock:
                self._deploying = False
    
    def _handle_kill(self) -> None:
        """Internal handler for Ctrl+Shift+K (kill switch)."""
        print("💀 Ctrl+Shift+K: KILL SWITCH ACTIVATED!")
        
        if self._on_kill is not None:
            try:
                self._on_kill()
            except Exception as e:
                print(f"⚠ Error in kill handler: {e}")
        
        # Stop self
        self.stop()
    
    def _handle_interrupt(self) -> None:
        """Internal handler for mouse click interrupt."""
        print("🖱 Mouse click detected - interrupt triggered")
        
        if self._on_interrupt is not None:
            try:
                self._on_interrupt()
            except Exception as e:
                print(f"⚠ Error in interrupt handler: {e}")
    
    def _handle_error_correct(self) -> None:
        """Internal handler for Ctrl+Alt+\\ (error correction)."""
        print("🔧 Ctrl+Alt+\\: Error Correction triggered!")
        
        if self._on_error_correct is not None:
            try:
                self._on_error_correct()
            except Exception as e:
                print(f"⚠ Error in error correction handler: {e}")
    
    @property
    def running(self) -> bool:
        """Check if the control protocol is running."""
        return self._running


# ============================================================
# Integrated Control Protocol (Full Pipeline)
# ============================================================

class IntegratedControlProtocol(ControlProtocol):
    """
    Extended ControlProtocol with integrated PhantomKey components.
    
    This class wires up GhostHand, StealthPerception, and ContextBrain
    with the hotkey handlers for a complete end-to-end system.
    
    Usage:
        from core.ghost_hand import GhostHand
        from core.stealth_capture import StealthPerception
        from core.context_brain import ContextBrain
        
        ghost_hand = GhostHand()
        perception = StealthPerception()
        brain = ContextBrain()
        
        protocol = IntegratedControlProtocol(ghost_hand, perception, brain)
        protocol.start()
    """
    
    def __init__(
        self,
        ghost_hand: Any = None,
        perception: Any = None,
        brain: Any = None,
        on_kill: Optional[Callable[[], None]] = None
    ):
        """
        Initialize the integrated control protocol.
        
        Args:
            ghost_hand: GhostHand instance for keyboard interception
            perception: StealthPerception instance for screen capture
            brain: ContextBrain instance for AI processing
            on_kill: External kill callback (in addition to internal cleanup)
        """
        super().__init__()
        
        self.ghost_hand = ghost_hand
        self.perception = perception
        self.brain = brain
        self._external_kill = on_kill
        
        # Wire up internal handlers
        self.set_capture_handler(self._integrated_capture)
        self.set_deploy_handler(self._integrated_deploy)
        self.set_kill_handler(self._integrated_kill)
        self.set_interrupt_handler(self._integrated_interrupt)
    
    def _integrated_capture(self) -> None:
        """Integrated Ctrl+Alt+[ handler."""
        if self.perception is not None:
            self.perception.add_evidence()
            count = self.perception.get_evidence_count()
            print(f"📸 Screenshot captured! Evidence stack: {count}")
        else:
            print("⚠ No perception module configured")
    
    def _integrated_deploy(self) -> None:
        """
        Integrated Ctrl+Alt+] handler with context-aware logic.
        
        CASE A (Resume Only): If evidence stack is EMPTY:
            - User has NOT requested a new solution (didn't press Ctrl+Alt+[)
            - Simply resume GhostHand to continue typing existing solution
            
        CASE B (Regenerate): If evidence stack HAS ITEMS:
            - User manually added new context (pressed Ctrl+Alt+[) while paused
            - Pause hand, grab evidence, call AI, load NEW solution, resume
        """
        # Check if evidence stack is empty to determine action
        has_new_evidence = (
            self.perception is not None and 
            hasattr(self.perception, 'has_evidence') and 
            self.perception.has_evidence()
        )
        
        # CASE A: No new evidence - just resume typing existing solution
        if not has_new_evidence:
            print("▶ Ctrl+Alt+]: Resuming existing solution (no new evidence)")
            if self.ghost_hand is not None and hasattr(self.ghost_hand, 'resume'):
                self.ghost_hand.resume()
                print("▶ GhostHand resumed")
            return
        
        # CASE B: New evidence exists - regenerate solution with AI
        print("🔄 Ctrl+Alt+]: New evidence detected - regenerating solution...")
        
        # Pause GhostHand during AI processing
        if self.ghost_hand is not None and hasattr(self.ghost_hand, 'pause'):
            self.ghost_hand.pause()
            print("⏸ GhostHand paused for deployment")
        
        try:
            # Get evidence images (this flushes the stack)
            images = self.perception.deploy_evidence(capture_on_deploy=False)
            print(f"📷 Deploying with {len(images)} screenshot(s)")
            
            # Process with AI
            if self.brain is not None:
                print("🤖 Sending to AI...")
                code = self.brain.process_evidence(images=images)
                
                if code:
                    # Load solution into GhostHand
                    if self.ghost_hand is not None and hasattr(self.ghost_hand, 'load_solution'):
                        self.ghost_hand.load_solution(code)
                        print(f"✅ Solution loaded: {len(code)} chars")
                else:
                    print("⚠ AI returned empty response")
            else:
                print("⚠ No brain module configured")
        
        except Exception as e:
            print(f"⚠ Deployment error: {e}")
        
        finally:
            # Resume GhostHand
            if self.ghost_hand is not None and hasattr(self.ghost_hand, 'resume'):
                self.ghost_hand.resume()
                print("▶ GhostHand resumed")
    
    def _integrated_interrupt(self) -> None:
        """Integrated mouse interrupt handler."""
        # Pause GhostHand for manual typing
        if self.ghost_hand is not None and hasattr(self.ghost_hand, 'pause'):
            self.ghost_hand.pause()
            print("⏸ GhostHand paused for manual input")
            print("   Press Ctrl+Alt+] to resume with new solution")
    
    def _integrated_kill(self) -> None:
        """Integrated kill switch handler."""
        print("💀 Executing kill sequence...")
        
        # Stop GhostHand
        if self.ghost_hand is not None and hasattr(self.ghost_hand, 'stop'):
            self.ghost_hand.stop()
            print("   ✓ GhostHand stopped")
        
        # Clear evidence
        if self.perception is not None and hasattr(self.perception, 'clear_evidence'):
            self.perception.clear_evidence()
            print("   ✓ Evidence cleared")
        
        # Call external kill callback
        if self._external_kill is not None:
            self._external_kill()
        
        print("💀 Kill sequence complete")
    
    def start_full(self) -> bool:
        """
        Start the full integrated system including GhostHand.
        
        Returns:
            True if started successfully
        """
        # Start GhostHand first
        if self.ghost_hand is not None and hasattr(self.ghost_hand, 'start'):
            self.ghost_hand.start()
            print("✓ GhostHand started")
        
        # Start control protocol
        return self.start()
    
    def stop_full(self) -> None:
        """Stop the full integrated system."""
        # Stop control protocol
        self.stop()
        
        # Stop GhostHand
        if self.ghost_hand is not None and hasattr(self.ghost_hand, 'stop'):
            self.ghost_hand.stop()
            print("✓ GhostHand stopped")
