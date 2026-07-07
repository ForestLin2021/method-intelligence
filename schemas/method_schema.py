"""
Pydantic schemas for pharmaceutical method documents.
Based on Example2-Ferrous Sulfate Solution structure.
"""

from pydantic import BaseModel
from typing import List, Optional


class EquipmentItem(BaseModel):
    name: str
    specification: Optional[str] = None
    quantity: Optional[str] = None


class MaterialItem(BaseModel):
    name: str
    quantity: Optional[str] = None
    unit: Optional[str] = None
    specification: Optional[str] = None


class Step(BaseModel):
    stepNumber: str  # str to support sub-steps like "3.1", "3.2"
    description: str
    notes: Optional[str] = None


class MethodDocument(BaseModel):
    documentTitle: str
    documentNumber: Optional[str] = None
    version: Optional[str] = None
    equipmentRequirements: List[EquipmentItem] = []
    materialRequirements: List[MaterialItem] = []
    steps: List[Step] = []
    safetyNotes: Optional[str] = None
    references: Optional[List[str]] = []
