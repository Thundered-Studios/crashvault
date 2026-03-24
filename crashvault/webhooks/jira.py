"""Jira webhook provider for CrashVault."""

import json
import base64
from typing import Dict, Any, Optional
from datetime import datetime
import requests

from .base import WebhookProvider


class JiraWebhook(WebhookProvider):
    """Webhook provider for Jira issues."""
    
    name = "jira"
    display_name = "Jira"
    
    def __init__(self, url: str, secret: Optional[str] = None, **kwargs):
        """
        Initialize Jira webhook.
        
        Args:
            url: Jira instance URL (e.g., https://your-domain.atlassian.net)
            secret: API token or password for authentication
            kwargs: Additional options including username, project, issue_type
        """
        super().__init__(url, secret, **kwargs)
        self.username = kwargs.get("username")
        self.project_key = kwargs.get("project", kwargs.get("project_key"))
        self.issue_type = kwargs.get("issue_type", "Bug")
        self.api_url = f"{url.rstrip('/')}/rest/api/2/issue"
        
    def send(self, event: Dict[str, Any]) -> bool:
        """Create a Jira issue from a CrashVault event."""
        try:
            # Extract relevant data from event
            issue_data = event.get("issue", {})
            error_data = event.get("error", {})
            
            # Build Jira issue payload
            summary = f"[CrashVault] {issue_data.get('title', 'Unknown error')}"
            
            # Build description
            description_parts = []
            
            if error_data.get("message"):
                description_parts.append(f"**Error Message:** {error_data['message']}")
            
            if error_data.get("type"):
                description_parts.append(f"**Error Type:** {error_data['type']}")
            
            if issue_data.get("file"):
                description_parts.append(f"**File:** `{issue_data['file']}`")
            
            if issue_data.get("line"):
                description_parts.append(f"**Line:** {issue_data['line']}")
            
            if error_data.get("traceback"):
                description_parts.append("\n**Traceback:**")
                description_parts.append(f"```\n{error_data['traceback'][:1000]}\n```")
            
            if issue_data.get("metadata"):
                description_parts.append("\n**Metadata:**")
                for key, value in issue_data["metadata"].items():
                    description_parts.append(f"- {key}: {value}")
            
            description = "\n\n".join(description_parts)
            
            # Build Jira issue
            payload = {
                "fields": {
                    "project": {
                        "key": self.project_key
                    },
                    "summary": summary,
                    "description": {
                        "type": "doc",
                        "version": 1,
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": description
                                    }
                                ]
                            }
                        ]
                    },
                    "issuetype": {
                        "name": self.issue_type
                    },
                    "labels": ["crashvault", "automated"]
                }
            }
            
            # Add severity as priority if available
            severity = issue_data.get("severity", "medium")
            priority_map = {
                "critical": "Highest",
                "high": "High", 
                "medium": "Medium",
                "low": "Low"
            }
            if severity in priority_map:
                payload["fields"]["priority"] = {"name": priority_map[severity]}
            
            # Prepare authentication
            auth = None
            if self.username and self.secret:
                # Basic auth for Jira Cloud/Server
                auth = (self.username, self.secret)
            elif self.secret and not self.username:
                # Assume secret is a bearer token for Jira Cloud REST API
                headers = {"Authorization": f"Bearer {self.secret}"}
            
            # Send request
            response = requests.post(
                self.api_url,
                json=payload,
                auth=auth,
                headers=headers if 'headers' in locals() else {},
                timeout=30
            )
            
            response.raise_for_status()
            
            # Log success
            issue_key = response.json().get("key")
            self.logger.info(f"Created Jira issue: {issue_key}")
            
            # Store Jira issue reference in CrashVault metadata
            if "metadata" not in issue_data:
                issue_data["metadata"] = {}
            issue_data["metadata"]["jira_issue"] = issue_key
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to create Jira issue: {e}")
            return False
    
    @classmethod
    def validate_config(cls, config: Dict[str, Any]) -> bool:
        """Validate Jira configuration."""
        required = ["url", "username", "secret", "project"]
        for field in required:
            if field not in config:
                raise ValueError(f"Missing required field: {field}")
        
        # Validate URL format
        url = config["url"]
        if not (url.startswith("http://") or url.startswith("https://")):
            raise ValueError("URL must start with http:// or https://")
        
        return True
    
    @classmethod
    def get_config_schema(cls) -> Dict[str, Any]:
        """Return configuration schema for Jira webhook."""
        return {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Jira instance URL (e.g., https://your-domain.atlassian.net)"
                },
                "username": {
                    "type": "string", 
                    "description": "Jira username/email"
                },
                "secret": {
                    "type": "string",
                    "description": "Jira API token or password"
                },
                "project": {
                    "type": "string",
                    "description": "Jira project key (e.g., PROJ)"
                },
                "issue_type": {
                    "type": "string",
                    "description": "Jira issue type (default: Bug)",
                    "default": "Bug"
                }
            },
            "required": ["url", "username", "secret", "project"]
        }