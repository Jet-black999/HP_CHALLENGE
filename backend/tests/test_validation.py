import pytest
from pydantic import ValidationError

from app.schemas.inventory import AvailabilityQuery, InventoryFilters


@pytest.mark.parametrize("quantity", [0, -1, True, 1.5, "2"])
def test_quantity_must_be_a_positive_integer(quantity):
    with pytest.raises(ValidationError):
        AvailabilityQuery(quantity=quantity)


@pytest.mark.parametrize("memory", [-1, True, 1.5])
def test_memory_must_be_a_nonnegative_integer(memory):
    with pytest.raises(ValidationError):
        InventoryFilters(min_memory_gb=memory)
