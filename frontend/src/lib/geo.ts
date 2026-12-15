/** The person's live location (with their permission) and the name of the place. */
import { get } from "@/lib/api";

export type Point = { lat: number; lng: number; accuracy?: number };
export type Place = {
  found: boolean; place_name?: string; locality?: string; district?: string; state?: string; pincode?: string;
  coords: string; served: boolean; hub: { id: string; name: string } | null;
};
export type GeoProblem = "insecure" | "unsupported" | "denied" | "unavailable" | "timeout";

export class GeoError extends Error {
  code: GeoProblem;
  constructor(code: GeoProblem) {
    super(code);
    this.code = code;
  }
}

export function locate(timeoutMs = 15000): Promise<Point> {
  return new Promise((resolve, reject) => {
    if (!window.isSecureContext) return reject(new GeoError("insecure"));
    if (!("geolocation" in navigator)) return reject(new GeoError("unsupported"));
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: Math.round(p.coords.accuracy) }),
      (e) => reject(new GeoError(e.code === 1 ? "denied" : e.code === 3 ? "timeout" : "unavailable")),
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 60000 },
    );
  });
}

export function placeFor(p: Point): Promise<Place> {
  return get<Place>(`/api/geo/reverse?lat=${p.lat}&lng=${p.lng}`);
}

export type Found = { place_name: string; lat: number; lng: number; district?: string; state?: string; pincode?: string };

export async function searchPlaces(q: string): Promise<Found[]> {
  if (q.trim().length < 3) return [];
  return (await get<{ items: Found[] }>(`/api/geo/search?q=${encodeURIComponent(q.trim())}`)).items;
}

export function mapsLink(lat: number, lng: number): string {
  return `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;
}

export function directionsLink(lat: number, lng: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}
