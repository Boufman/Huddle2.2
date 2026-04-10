# backend/tests/test_work_orders.py
"""
Work order CRUD and workflow test suite
"""
import pytest
from httpx import AsyncClient
from faker import Faker

fake = Faker()


@pytest.mark.asyncio
class TestWorkOrderCRUD:
    """Test work order creation, reading, updating, deletion."""

    async def test_create_work_order_success(self, auth_client: AsyncClient):
        """Test creating a new work order."""
        wo_data = {
            "wo_id": f"WO-{fake.bothify('####')}",
            "serial_number": fake.bothify('SN-??????-####'),
            "asset_id": f"ASSET-{fake.bothify('####')}",
            "model": fake.bothify('Model-???-###'),
            "manufacturer": fake.company(),
            "location": fake.city(),
            "problem_description": "Equipment not powering on",
            "work_performed": "Replaced power supply unit",
            "parts_used": ["PSU-12V-5A", "Cable-IEC-C13"],
            "risk_level": "Medium",
            "compliance": {
                "electrical_safety": True,
                "performance_verification": True,
                "calibration": False,
                "visual_inspection": True,
                "parts_traceability": True,
                "risk_assessment": True,
                "documentation": True
            },
            "technician_notes": "Tested after replacement - all systems operational",
            "status": "draft"
        }

        response = await auth_client.post("/api/workorders", json=wo_data)
        assert response.status_code == 200

        data = response.json()
        assert data["wo_id"] == wo_data["wo_id"]
        assert data["serial_number"] == wo_data["serial_number"]
        assert data["model"] == wo_data["model"]
        assert "id" in data
        assert "created_at" in data
        assert "user_id" in data
        assert data["status"] == "draft"
        assert data["customer_signed"] is False

        return data  # Return for use in other tests

    async def test_create_work_order_minimal_fields(self, auth_client: AsyncClient):
        """Test creating work order with only required fields."""
        minimal_data = {
            "wo_id": f"WO-{fake.bothify('####')}",
            "serial_number": fake.bothify('SN-######'),
        }

        response = await auth_client.post("/api/workorders", json=minimal_data)
        assert response.status_code == 200

        data = response.json()
        assert data["wo_id"] == minimal_data["wo_id"]
        assert data["parts_used"] == []
        assert data["risk_level"] == "Low"  # Default

    async def test_list_work_orders(self, auth_client: AsyncClient):
        """Test listing work orders for current user."""
        # Create 3 work orders
        for i in range(3):
            wo_data = {
                "wo_id": f"WO-TEST-{i}",
                "serial_number": f"SN-{fake.bothify('######')}",
            }
            await auth_client.post("/api/workorders", json=wo_data)

        # List work orders
        response = await auth_client.get("/api/workorders?limit=50")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 3

        # Should be sorted by created_at descending
        for i in range(len(data) - 1):
            assert data[i]["created_at"] >= data[i + 1]["created_at"]

    async def test_get_work_order_by_id(self, auth_client: AsyncClient, sample_work_order):
        """Test retrieving a specific work order."""
        wo_id = sample_work_order["id"]

        response = await auth_client.get(f"/api/workorders/{wo_id}")
        assert response.status_code == 200

        data = response.json()
        assert data["id"] == wo_id
        assert data["wo_id"] == sample_work_order["wo_id"]

    async def test_get_nonexistent_work_order(self, auth_client: AsyncClient):
        """Test retrieving non-existent work order returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"

        response = await auth_client.get(f"/api/workorders/{fake_id}")
        assert response.status_code == 404

    async def test_update_work_order(self, auth_client: AsyncClient, sample_work_order):
        """Test updating an existing work order."""
        wo_id = sample_work_order["id"]

        update_data = {
            **sample_work_order,
            "work_performed": "Updated work description - replaced circuit board",
            "parts_used": ["Circuit-Board-V2", "Thermal-Paste"],
            "status": "in_progress"
        }

        response = await auth_client.put(f"/api/workorders/{wo_id}", json=update_data)
        assert response.status_code == 200

        data = response.json()
        assert data["work_performed"] == update_data["work_performed"]
        assert data["parts_used"] == update_data["parts_used"]
        assert data["status"] == "in_progress"
        assert data["updated_at"] > data["created_at"]

    async def test_complete_work_order(self, auth_client: AsyncClient, sample_work_order):
        """Test marking a work order as completed."""
        wo_id = sample_work_order["id"]

        response = await auth_client.post(f"/api/workorders/{wo_id}/complete")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "completed"
        assert data["updated_at"] > sample_work_order["created_at"]

    async def test_user_cannot_access_others_work_orders(
        self, auth_client: AsyncClient, other_auth_client: AsyncClient
    ):
        """Test that users can only access their own work orders."""
        # User 1 creates a work order
        wo_data = {
            "wo_id": f"WO-PRIVATE-{fake.bothify('####')}",
            "serial_number": fake.bothify('SN-######'),
        }
        create_response = await auth_client.post("/api/workorders", json=wo_data)
        wo_id = create_response.json()["id"]

        # User 2 tries to access it
        response = await other_auth_client.get(f"/api/workorders/{wo_id}")
        assert response.status_code == 404  # Should not be found


@pytest.mark.asyncio
class TestWorkOrderCompliance:
    """Test AS/NZS 3551 compliance features."""

    async def test_compliance_checklist_validation(self, auth_client: AsyncClient):
        """Test all compliance fields are properly tracked."""
        wo_data = {
            "wo_id": f"WO-COMPLIANCE-{fake.bothify('####')}",
            "serial_number": fake.bothify('SN-######'),
            "compliance": {
                "electrical_safety": True,
                "performance_verification": True,
                "calibration": True,
                "visual_inspection": True,
                "parts_traceability": True,
                "risk_assessment": True,
                "documentation": True
            }
        }

        response = await auth_client.post("/api/workorders", json=wo_data)
        data = response.json()

        assert data["compliance"]["electrical_safety"] is True
        assert data["compliance"]["performance_verification"] is True
        assert data["compliance"]["calibration"] is True
        assert data["compliance"]["visual_inspection"] is True
        assert data["compliance"]["parts_traceability"] is True
        assert data["compliance"]["risk_assessment"] is True
        assert data["compliance"]["documentation"] is True

    async def test_fsm_payload_generation(self, auth_client: AsyncClient):
        """Test ServiceMax FSM payload is auto-generated."""
        wo_data = {
            "wo_id": f"WO-FSM-{fake.bothify('####')}",
            "serial_number": fake.bothify('SN-######'),
            "problem_description": "Test problem",
            "work_performed": "Test work",
            "risk_level": "High"
        }

        response = await auth_client.post("/api/workorders", json=wo_data)
        data = response.json()

        assert "fsm_payload" in data
        assert data["fsm_payload"]["WorkOrder"]["Name"] == wo_data["wo_id"]
        assert data["fsm_payload"]["WorkOrder"]["SerialNumber"] == wo_data["serial_number"]
        assert data["fsm_payload"]["WorkOrder"]["Priority"] == "High"


@pytest.mark.asyncio
class TestWorkOrderAttachments:
    """Test photo and voice note attachments."""

    async def test_upload_photo_to_work_order(
        self, auth_client: AsyncClient, sample_work_order
    ):
        """Test uploading a photo attachment."""
        wo_id = sample_work_order["id"]

        # Create a fake image (1x1 red pixel PNG)
        fake_image = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00'
            b'\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT'
            b'\x08\x99c\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\r\xa2\xd3\x00'
            b'\x00\x00\x00IEND\xaeB`\x82'
        )

        files = {"file": ("test_photo.png", fake_image, "image/png")}

        response = await auth_client.post(
            f"/api/workorders/{wo_id}/photos",
            files=files
        )
        assert response.status_code == 200

        data = response.json()
        assert "photo_id" in data
        assert "filename" in data

        # Verify photo was added to work order
        wo_response = await auth_client.get(f"/api/workorders/{wo_id}")
        wo_data = wo_response.json()
        assert data["photo_id"] in wo_data["photo_ids"]

    async def test_photo_size_limit_enforcement(
        self, auth_client: AsyncClient, sample_work_order
    ):
        """Test that oversized photos are rejected."""
        wo_id = sample_work_order["id"]

        # Create a file larger than 10 MB
        oversized_file = b'X' * (11 * 1024 * 1024)

        files = {"file": ("huge.jpg", oversized_file, "image/jpeg")}

        response = await auth_client.post(
            f"/api/workorders/{wo_id}/photos",
            files=files
        )
        assert response.status_code == 413  # Payload Too Large


@pytest.mark.asyncio
class TestWorkOrderStats:
    """Test dashboard statistics."""

    async def test_dashboard_stats_calculation(self, auth_client: AsyncClient):
        """Test /api/stats/dashboard returns correct metrics."""
        # Create some work orders with different statuses
        for i in range(3):
            await auth_client.post("/api/workorders", json={
                "wo_id": f"WO-STATS-{i}",
                "serial_number": f"SN-{fake.bothify('######')}",
                "status": "completed" if i < 2 else "draft"
            })

        response = await auth_client.get("/api/stats/dashboard")
        assert response.status_code == 200

        data = response.json()
        assert "total_work_orders" in data
        assert "completed_work_orders" in data
        assert "draft_work_orders" in data
        assert "compliance_rate" in data
        assert data["total_work_orders"] >= 3
        assert data["completed_work_orders"] >= 2
        assert data["draft_work_orders"] >= 1
