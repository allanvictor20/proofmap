"""The part of the world proofmap covers."""

# A rough box around East Africa: south, north, west, east.
SOUTH, NORTH, WEST, EAST = -12.0, 15.0, 28.0, 52.0


def in_east_africa(latitude: float, longitude: float) -> bool:
    return SOUTH <= latitude <= NORTH and WEST <= longitude <= EAST
