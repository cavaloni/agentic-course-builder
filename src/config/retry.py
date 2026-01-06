"""Retry and timeout configuration for graph nodes.

This module provides configuration for:
- Per-node timeouts
- Max retry attempts
- Exponential backoff settings
- Node-specific configurations
"""

import os
import logging
from typing import Optional, Dict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class NodeTimeoutConfig:
    """Timeout configuration for a specific node."""

    node_name: str
    timeout_seconds: int
    max_retries: int
    backoff_base: float = 2.0  # Exponential backoff base
    backoff_max_seconds: int = 300  # Maximum backoff time
    jitter: bool = True  # Add randomness to backoff

    def get_retry_delay(self, attempt: int) -> float:
        """Calculate retry delay with exponential backoff.

        Args:
            attempt: Retry attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        import random
        import time

        # Calculate exponential backoff
        delay = min(
            self.backoff_base ** attempt,
            self.backoff_max_seconds
        )

        # Add jitter if enabled
        if self.jitter:
            delay = delay * (0.5 + random.random() * 0.5)

        return delay


@dataclass
class RetryConfig:
    """Global retry and timeout configuration.

    This configuration controls how the graph handles failures and timeouts
    across different nodes.
    """

    # Default settings
    default_timeout_seconds: int = 300  # 5 minutes
    default_max_retries: int = 3

    # Exponential backoff settings
    backoff_base: float = 2.0
    backoff_max_seconds: int = 300  # 5 minutes
    jitter_enabled: bool = True

    # Node-specific configurations
    node_configs: Dict[str, NodeTimeoutConfig] = field(default_factory=dict)

    # Global retry limits
    max_total_retries: int = 10  # Maximum retries across all nodes
    max_consecutive_failures: int = 5  # Stop after this many consecutive failures

    # Timeout for entire graph execution
    graph_timeout_seconds: Optional[int] = None  # No limit by default

    # LLM-specific settings
    llm_timeout_seconds: int = 120  # 2 minutes
    llm_max_retries: int = 5
    llm_backoff_base: float = 1.5  # More conservative for LLMs

    # Tool-specific settings
    tool_timeout_seconds: int = 60  # 1 minute
    tool_max_retries: int = 3

    def get_node_config(self, node_name: str) -> NodeTimeoutConfig:
        """Get timeout configuration for a specific node.

        Args:
            node_name: Name of the node

        Returns:
            NodeTimeoutConfig for the node
        """
        # Check for node-specific config
        if node_name in self.node_configs:
            return self.node_configs[node_name]

        # Determine timeout based on node type
        timeout = self.default_timeout_seconds
        max_retries = self.default_max_retries

        # LLM nodes get special treatment
        if any(keyword in node_name.lower() for keyword in [
            "architect", "router", "designer", "writer", "verifier"
        ]):
            timeout = self.llm_timeout_seconds
            max_retries = self.llm_max_retries

        # Tool nodes
        elif any(keyword in node_name.lower() for keyword in [
            "fetch", "search", "checker"
        ]):
            timeout = self.tool_timeout_seconds
            max_retries = self.tool_max_retries

        return NodeTimeoutConfig(
            node_name=node_name,
            timeout_seconds=timeout,
            max_retries=max_retries,
            backoff_base=self.backoff_base,
            backoff_max_seconds=self.backoff_max_seconds,
            jitter=self.jitter_enabled,
        )

    def add_node_config(
        self,
        node_name: str,
        timeout_seconds: Optional[int] = None,
        max_retries: Optional[int] = None,
        backoff_base: Optional[float] = None,
    ) -> None:
        """Add or update configuration for a specific node.

        Args:
            node_name: Name of the node
            timeout_seconds: Timeout in seconds (optional)
            max_retries: Maximum retry attempts (optional)
            backoff_base: Exponential backoff base (optional)
        """
        config = NodeTimeoutConfig(
            node_name=node_name,
            timeout_seconds=timeout_seconds or self.default_timeout_seconds,
            max_retries=max_retries or self.default_max_retries,
            backoff_base=backoff_base or self.backoff_base,
            backoff_max_seconds=self.backoff_max_seconds,
            jitter=self.jitter_enabled,
        )
        self.node_configs[node_name] = config
        logger.debug(f"Added config for node {node_name}: {timeout_seconds}s timeout, {max_retries} retries")

    @classmethod
    def from_env(cls) -> "RetryConfig":
        """Create RetryConfig from environment variables.

        Environment Variables:
            DEFAULT_TIMEOUT_SECONDS: Default timeout for nodes
            DEFAULT_MAX_RETRIES: Default max retry attempts
            BACKOFF_BASE: Exponential backoff base
            BACKOFF_MAX_SECONDS: Maximum backoff time
            GRAPH_TIMEOUT_SECONDS: Total graph execution timeout
            LLM_TIMEOUT_SECONDS: LLM-specific timeout
            LLM_MAX_RETRIES: LLM-specific max retries
            TOOL_TIMEOUT_SECONDS: Tool-specific timeout
            TOOL_MAX_RETRIES: Tool-specific max retries
            MAX_TOTAL_RETRIES: Maximum total retries
            MAX_CONSECUTIVE_FAILURES: Maximum consecutive failures

        Returns:
            RetryConfig instance
        """
        config = cls(
            default_timeout_seconds=int(os.getenv("DEFAULT_TIMEOUT_SECONDS", "300")),
            default_max_retries=int(os.getenv("DEFAULT_MAX_RETRIES", "3")),
            backoff_base=float(os.getenv("BACKOFF_BASE", "2.0")),
            backoff_max_seconds=int(os.getenv("BACKOFF_MAX_SECONDS", "300")),
            jitter_enabled=os.getenv("JITTER_ENABLED", "true").lower() == "true",
            max_total_retries=int(os.getenv("MAX_TOTAL_RETRIES", "10")),
            max_consecutive_failures=int(os.getenv("MAX_CONSECUTIVE_FAILURES", "5")),
            graph_timeout_seconds=int(os.getenv("GRAPH_TIMEOUT_SECONDS", "0")) or None,
            llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "5")),
            llm_backoff_base=float(os.getenv("LLM_BACKOFF_BASE", "1.5")),
            tool_timeout_seconds=int(os.getenv("TOOL_TIMEOUT_SECONDS", "60")),
            tool_max_retries=int(os.getenv("TOOL_MAX_RETRIES", "3")),
        )

        # Parse node-specific configs from environment
        # Format: NODE_CONFIG_<node_name>=<timeout>,<retries>
        for key, value in os.environ.items():
            if key.startswith("NODE_CONFIG_"):
                node_name = key[12:].lower()  # Remove NODE_CONFIG_ prefix
                try:
                    parts = value.split(",")
                    if len(parts) == 2:
                        timeout, retries = int(parts[0]), int(parts[1])
                        config.add_node_config(node_name, timeout, retries)
                except (ValueError, IndexError) as e:
                    logger.warning(f"Invalid node config format for {key}: {e}")

        return config

    def to_dict(self) -> dict:
        """Convert configuration to dictionary.

        Returns:
            Dictionary representation of config
        """
        return {
            "default_timeout_seconds": self.default_timeout_seconds,
            "default_max_retries": self.default_max_retries,
            "backoff_base": self.backoff_base,
            "backoff_max_seconds": self.backoff_max_seconds,
            "jitter_enabled": self.jitter_enabled,
            "max_total_retries": self.max_total_retries,
            "max_consecutive_failures": self.max_consecutive_failures,
            "graph_timeout_seconds": self.graph_timeout_seconds,
            "llm_timeout_seconds": self.llm_timeout_seconds,
            "llm_max_retries": self.llm_max_retries,
            "tool_timeout_seconds": self.tool_timeout_seconds,
            "tool_max_retries": self.tool_max_retries,
            "node_configs": {
                name: {
                    "timeout_seconds": config.timeout_seconds,
                    "max_retries": config.max_retries,
                }
                for name, config in self.node_configs.items()
            },
        }


# Global configuration instance
_global_config: Optional[RetryConfig] = None


def get_retry_config() -> RetryConfig:
    """Get the global retry configuration.

    Returns:
        RetryConfig instance (created from environment on first call)
    """
    global _global_config

    if _global_config is None:
        _global_config = RetryConfig.from_env()
        logger.info("Initialized retry configuration from environment")

    return _global_config


def reset_retry_config():
    """Reset the global retry configuration.

    This is primarily useful for testing.
    """
    global _global_config
    _global_config = None
