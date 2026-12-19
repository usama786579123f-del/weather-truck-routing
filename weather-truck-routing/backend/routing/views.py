import logging

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .planner import plan_trip
from .services import PlanError

log = logging.getLogger(__name__)


class PlanInputSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=100)
    destination = serializers.CharField(max_length=100)
    departure_date = serializers.DateField()
    departure_time = serializers.TimeField(input_formats=["%H:%M", "%H:%M:%S"])
    load_lb = serializers.FloatField(min_value=0, max_value=200_000)


def _error(code, message, status):
    return Response({"error": {"code": code, "message": message}}, status=status)


class PlanView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = PlanInputSerializer(data=request.data)
        if not serializer.is_valid():
            message = "; ".join(
                f"{field}: {' '.join(str(m) for m in msgs)}"
                for field, msgs in serializer.errors.items()
            )
            return _error("validation", message, 400)
        try:
            return Response(plan_trip(**serializer.validated_data))
        except PlanError as exc:
            return _error(exc.code, exc.message, exc.status)
        except Exception:  # noqa: BLE001 - last-resort guard so the UI always gets JSON
            log.exception("Unexpected error while planning a trip")
            return _error("unexpected", "Something went wrong on the server. Please try again.", 500)


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response({"status": "ok"})
