from typing import Any
from pydantic import BaseModel


class NodePosition(BaseModel):
    x: float
    y: float


class TopologyNode(BaseModel):
    id: str
    type: str  # router | switch | proxmox_host | bridge | vm | lxc
    label: str
    data: dict[str, Any] = {}
    position: NodePosition | None = None


class TopologyEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str | None = None
    data: dict[str, Any] = {}


class Topology(BaseModel):
    nodes: list[TopologyNode]
    edges: list[TopologyEdge]
    updated_at: str
