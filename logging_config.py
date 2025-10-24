#!/usr/bin/env python3
"""
Simple centralized logging configuration following FastAPI patterns.
Provides YAML-based configuration with environment-aware formatters.
"""

import logging
import logging.config
import os
from typing import Dict, Any

from pythonjsonlogger.json import JsonFormatter


class ContextFormatter(logging.Formatter):
    """FastAPI-style formatter that optionally shows context fields."""
    
    def format(self, record):
        # Get the basic formatted message
        main_msg = super().format(record)
        
        # Extract extra fields for context display
        extra_fields = {}
        for key, value in record.__dict__.items():
            # Skip standard logging fields
            if key not in {
                'name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 'filename',
                'module', 'lineno', 'funcName', 'created', 'msecs', 'relativeCreated',
                'thread', 'threadName', 'processName', 'process', 'getMessage', 'exc_info',
                'exc_text', 'stack_info', 'message', 'asctime', 'taskName'
            }:
                extra_fields[key] = value
        
        # Add context if present
        if extra_fields:
            context_parts = []
            for key, value in extra_fields.items():
                # Truncate long values for readability
                if isinstance(value, str) and len(value) > 50:
                    value = value[:47] + "..."
                elif isinstance(value, (list, dict)) and len(str(value)) > 50:
                    value = str(value)[:47] + "..."
                context_parts.append(f"{key}={value}")
            
            context_str = " ".join(context_parts)
            main_msg += f" \033[2m[{context_str}]\033[0m"
        
        return main_msg


def get_log_level() -> str:
    """Get log level from environment variable with INFO as default."""
    return os.getenv("LOG_LEVEL", "INFO").upper()


def is_development_environment() -> bool:
    """Check if running in development environment."""
    env = os.getenv("ENVIRONMENT", "development").lower()
    return env in ("development", "dev", "local")


def get_logging_config() -> Dict[str, Any]:
    """Get logging configuration based on environment."""
    log_level = get_log_level()
    environment = os.getenv("ENVIRONMENT", "development")
    is_dev = is_development_environment()
    
    if is_dev:
        # Development configuration with simple colored format
        config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "()": "logging_config.ContextFormatter",
                    "format": "\033[2m%(asctime)s\033[0m | \033[1m%(levelname)-8s\033[0m | \033[2m%(name)s:%(funcName)s:%(lineno)d\033[0m | %(message)s",
                    "datefmt": "%H:%M:%S"
                },
                "simple": {
                    "format": "%(levelname)s | %(name)s | %(message)s"
                }
            },
            "handlers": {
                "default": {
                    "formatter": "default",
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout"
                }
            },
            "loggers": {
                "openai": {
                    "level": "WARNING",
                    "handlers": ["default"],
                    "propagate": False
                },
                "httpx": {
                    "level": "WARNING", 
                    "handlers": ["default"],
                    "propagate": False
                },
                "httpcore": {
                    "level": "WARNING", 
                    "handlers": ["default"],
                    "propagate": False
                },
                "langchain": {
                    "level": "WARNING",
                    "handlers": ["default"], 
                    "propagate": False
                }
            },
            "root": {
                "level": log_level,
                "handlers": ["default"]
            }
        }
    else:
        # Production configuration with JSON format
        config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "()": "pythonjsonlogger.json.JsonFormatter",
                    "format": "%(asctime)s %(levelname)s %(name)s %(funcName)s %(lineno)d %(message)s",
                    "rename_fields": {
                        "asctime": "timestamp",
                        "levelname": "level",
                        "funcName": "function",
                        "lineno": "line"
                    },
                    "static_fields": {
                        "service": "data-ai-pipeline",
                        "environment": environment
                    },
                    "timestamp": True
                }
            },
            "handlers": {
                "default": {
                    "formatter": "json",
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stdout"
                }
            },
            "loggers": {
                "openai": {
                    "level": "WARNING",
                    "handlers": ["default"],
                    "propagate": False
                },
                "httpx": {
                    "level": "WARNING",
                    "handlers": ["default"], 
                    "propagate": False
                },
                "httpcore": {
                    "level": "WARNING", 
                    "handlers": ["default"],
                    "propagate": False
                },
                "langchain": {
                    "level": "WARNING",
                    "handlers": ["default"],
                    "propagate": False
                }
            },
            "root": {
                "level": log_level,
                "handlers": ["default"]
            }
        }
    
    return config


def setup_logging():
    """Configure logging using dictConfig like FastAPI."""
    config = get_logging_config()
    logging.config.dictConfig(config)


def get_logger(name: str = None) -> logging.Logger:
    """Get a configured logger."""
    if name:
        return logging.getLogger(name)
    return logging.getLogger()


# Initialize logging when imported
setup_logging()