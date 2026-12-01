"""Outbound alert delivery gateway interface & deterministic adapter (outside dashboard)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import UUID

DeliveryStatus = Literal["queued", "sent", "failed"]


@dataclass(frozen=True)
class AlertDeliveryReceipt:
    """Deterministic delivery metadata recorded per union dispatch."""

    delivery_provider: str
    provider_request_id: str
    delivery_status: DeliveryStatus
    delivery_attempts: int = 1


class AlertDeliveryGateway(Protocol):
    """Port interface for SMS/WhatsApp/IVR gateways outside app/modules/dashboard."""

    async def deliver_union_alert(
        self,
        *,
        dispatch_id: UUID,
        union_id: str,
        script_id: str,
        recipients_count: int,
        bangla_text: str,
        audio_asset_path: str,
    ) -> AlertDeliveryReceipt:
        """Deliver a fixed Bangla script alert to union recipients and return receipt."""
        ...


class DeterministicAlertGateway:
    """Local/offline-safe adapter recording deterministic request IDs without external calls."""

    def __init__(self, provider_name: str = "deterministic-gateway") -> None:
        self._provider_name = provider_name

    async def deliver_union_alert(
        self,
        *,
        dispatch_id: UUID,
        union_id: str,
        script_id: str,
        recipients_count: int,
        bangla_text: str,
        audio_asset_path: str,
    ) -> AlertDeliveryReceipt:
        short_id = dispatch_id.hex[:12]
        return AlertDeliveryReceipt(
            delivery_provider=self._provider_name,
            provider_request_id=f"gw-{union_id}-{script_id.lower()}-{short_id}",
            delivery_status="queued",
            delivery_attempts=1,
        )
