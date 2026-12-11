
from rest_framework import serializers
from django.contrib.auth.models import User

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import UserProfile
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken

# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
        ]

    def validate_email(self, value):

        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Email already registered"
            )

        return value

    def create(self, validated_data):

        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )

        return user


# --------------------------------------------------
# EMAIL LOGIN SERIALIZER
# --------------------------------------------------


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):

    username_field = "email"

    def validate(self, attrs):

        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password")

        user = User.objects.filter(
            email__iexact=email
        ).first()

        if user is None:
            raise serializers.ValidationError(
                {"detail": "Invalid email or password."}
            )

        if not user.is_active:
            raise serializers.ValidationError(
                {"detail": "This account is inactive."}
            )

        authenticated_user = authenticate(
            request=self.context.get("request"),
            username=user.username,
            password=password
        )

        if authenticated_user is None:
            raise serializers.ValidationError(
                {"detail": "Invalid email or password."}
            )

        refresh = RefreshToken.for_user(authenticated_user)

        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }

# --------------------------------------------------
# USER PROFILE SERIALIZER
# --------------------------------------------------

class UserProfileSerializer(serializers.ModelSerializer):

    id = serializers.IntegerField(
        source="user.id",
        read_only=True
    )

    username = serializers.CharField(
        source="user.username",
        read_only=True
    )

    email = serializers.EmailField(
        source="user.email",
        read_only=True
    )

    is_staff = serializers.BooleanField(
        source="user.is_staff",
        read_only=True
    )

    is_superuser = serializers.BooleanField(
        source="user.is_superuser",
        read_only=True
    )

    first_name = serializers.CharField(
        source="user.first_name",
        required=False,
        allow_blank=True,
        max_length=150,
    )

    last_name = serializers.CharField(
        source="user.last_name",
        required=False,
        allow_blank=True,
        max_length=150,
    )

    class Meta:

        model = UserProfile

        fields = [
            "id",
            "username",
            "email",
            "is_staff",
            "is_superuser",
            "first_name",
            "last_name",
            "phone",
            "address",
            "city",
            "state",
            "pincode",
        ]

    # --------------------------------------------------
    # PHONE VALIDATION
    # --------------------------------------------------

    def validate_phone(self, value):

        cleaned = value.strip()

        if cleaned and not all(
            c.isdigit() or c in "+- "
            for c in cleaned
        ):

            raise serializers.ValidationError(
                "Enter a valid phone number."
            )

        return cleaned

    # --------------------------------------------------
    # PINCODE VALIDATION
    # --------------------------------------------------

    def validate_pincode(self, value):

        cleaned = value.strip()

        if cleaned and (
            len(cleaned) < 4 or len(cleaned) > 10
        ):

            raise serializers.ValidationError(
                "Pincode must be between 4 and 10 characters."
            )

        return cleaned

    # --------------------------------------------------
    # UPDATE USER AND PROFILE
    # --------------------------------------------------

    def update(self, instance, validated_data):

        user_data = validated_data.pop("user", {})

        # Update Django User fields
        if user_data:

            user = instance.user

            for attr, value in user_data.items():
                setattr(user, attr, value)

            user.save(
                update_fields=list(user_data.keys())
            )

        # Update UserProfile fields
        for attr, value in validated_data.items():

            setattr(instance, attr, value)

        instance.save()

        return instance


# --------------------------------------------------
# ADMIN USER MANAGEMENT SERIALIZER
# --------------------------------------------------

class AdminUserSerializer(serializers.ModelSerializer):
    phone = serializers.SerializerMethodField()
    address = serializers.SerializerMethodField()
    city = serializers.SerializerMethodField()
    state = serializers.SerializerMethodField()
    pincode = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "address",
            "city",
            "state",
            "pincode",
            "is_active",
            "is_staff",
            "is_superuser",
            "date_joined",
        ]
        read_only_fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "address",
            "city",
            "state",
            "pincode",
            "is_staff",
            "is_superuser",
            "date_joined",
        ]

    def _get_profile(self, obj):
        return getattr(obj, "profile", None)

    def get_phone(self, obj):
        profile = self._get_profile(obj)
        return profile.phone if profile else ""

    def get_address(self, obj):
        profile = self._get_profile(obj)
        return profile.address if profile else ""

    def get_city(self, obj):
        profile = self._get_profile(obj)
        return profile.city if profile else ""

    def get_state(self, obj):
        profile = self._get_profile(obj)
        return profile.state if profile else ""

    def get_pincode(self, obj):
        profile = self._get_profile(obj)
        return profile.pincode if profile else ""
