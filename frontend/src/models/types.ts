// Contratos (DTO) que devuelve el backend. Sin lógica de negocio: solo forma de los datos.

export type Role =
  | "admin"
  | "reception"
  | "kitchen"
  | "housekeeping"
  | "room_service"
  | "maintenance"
  | "transport";

export interface Me {
  id: number;
  username: string;
  name: string;
  role: Role;
  team: string;
  notifications_enabled: boolean;
  all_floors: boolean;
  floor_ids: number[];
  uses_floor_selector: boolean;
  supervised_teams: string[];
  modes?: { email: "console" | "resend"; flights: "mock" | "aerodatabox" };
}

export interface BookingView {
  id: number;
  reference: string;
  guest_name: string;
  room: string;
  room_type: string;
  check_in: string;
  check_out: string;
  guests: number;
  status: "pending_demo_payment" | "confirmed_demo_paid" | "expired" | "cancelled" | string;
  stay_status: "expected" | "checked_in" | "checked_out" | null;
  payment: string;
  total_text: string;
  hold_expires_at: string | null;
  transfers_selected: number;
}

export interface BookingDetail extends BookingView {
  email: string;
  floor: number | null;
  adults: number;
  children: number;
  created_at: string | null;
  demo_paid_at: string | null;
  document_hint: string;
  extras: {
    transfers?: { direction: string; flight_number: string; service_date: string; passengers: number; price_cents: number }[];
    extras?: { name: string; persons: number; nights: number; subtotal_text: string }[];
    bed?: { code: string; label: string };
  } | null;
  checked_in_at: string | null;
  checked_out_at: string | null;
  emails: { kind: string; status: string; sent_at: string | null; error: string | null }[];
}

export interface TodayBoard {
  date: string;
  arrivals: BookingView[];
  in_house: BookingView[];
  departures: BookingView[];
  unpaid_holds: BookingView[];
  pending_pickups: { id: number; reference: string; custody: string | null }[];
  lost_item_reviews: { id: number; reference: string; priority: string }[];
  upgrade_interests: { id: number; booking_id: number | null; need: string }[];
}

export interface FoundItem {
  id: number;
  category: string;
  brand: string | null;
  color: string | null;
  distinctive_feature: string | null;
  room: string | null;
  place: string | null;
  found_at: string;
  custody: string;
  status: string;
}

export interface LostCase {
  id: number;
  reference: string;
  claimant: string;
  category: string;
  description: { brand: string | null; color: string | null; distinctive: string | null; place: string | null };
  priority: string;
  status: string;
  stay: string | null;
  identity_verified: boolean;
  email_verified: boolean;
  found_item_id: number | null;
  created_at: string;
}

export interface CandidateItem extends FoundItem {
  strong: boolean;
  candidate: boolean;
}

export interface LostCaseDetail {
  id: number;
  reference: string;
  claimant: string;
  category: string;
  description: LostCase["description"];
  free_text: string | null;
  priority: string;
  status: string;
  stay: { reference: string; room: string; check_in: string; check_out: string; booking_id: number } | null;
  identity_verified: boolean;
  email_verified: boolean;
  has_email: boolean;
  found_item: FoundItem | null;
  pickup_expires_at: string | null;
  delivered_at: string | null;
  delivered_to: string | null;
  created_at: string;
  candidates: CandidateItem[];
}

export interface Lead {
  id: number;
  need: string;
  reason: string | null;
  budget: string | null;
  contact: string | null;
  consent: boolean;
  source: string;
  status: string;
  booking_id: number | null;
  created_at: string;
}

export interface HistoryEntry {
  at: string;
  event: string;
  actor?: string;
  name?: string;
  detail?: string;
  [k: string]: unknown;
}

export interface RoomRequest {
  id: number;
  reference: string;
  type: string;
  team: string;
  room: string | null;
  floor_id: number | null;
  description: string;
  items: { name: string; quantity: number; unit_price_cents?: number }[] | null;
  total_text: string | null;
  meal: "almuerzo" | "cena" | null;
  included_in_plan: boolean;
  priority: "urgent" | "medium" | "normal" | string;
  priority_reason: string | null;
  status: "pending" | "in_progress" | "ready" | "completed" | "cancelled" | string;
  assigned_to: number | null;
  eta_minutes: number | null;
  version: number;
  pending_change: { items?: { name: string; quantity: number }[]; cancel?: boolean; reason?: string } | null;
  change_status: "pending" | "accepted" | "rejected" | null;
  follow_up_count: number;
  last_follow_up_reason: string | null;
  minutes_since_progress: number;
  parent_request_id: number | null;
  history: HistoryEntry[];
  created_at: string;
}

export interface NotificationItem {
  id: number;
  type: string;
  resource: string;
  priority: string;
  created_at?: string;
}

export interface MenuItem {
  id: number;
  name: string;
  category: string;
  price_cents: number;
  stock_qty: number | null;
  available: boolean;
  description: string;
  ingredients: string;
  allergens: string[];
  allergens_verified: boolean;
  sale_from: string;
  sale_until: string;
}

export interface TransferRequest {
  id: number;
  booking: string;
  guest: string;
  direction: "airport_to_hotel" | "hotel_to_airport";
  service_date: string;
  flight: string;
  passengers: number;
  flight_time_text: string | null;
  flight_status: string | null;
  flight_source: string | null;
  flight_checked_text: string | null;
  flight_unverified: boolean;
  run_id: number | null;
  status: string;
  price_text: string;
}

export interface TransferRun {
  id: number;
  direction: "airport_to_hotel" | "hotel_to_airport";
  service_date: string;
  airport: string;
  terminal: string | null;
  departure_text: string | null;
  arrival_text: string | null;
  capacity: number;
  occupied: number;
  vehicle: string | null;
  driver: string | null;
  status: "draft" | "confirmed" | "en_route" | "completed" | "cancelled" | string;
  departure_local: string | null;
  arrival_local: string | null;
  driver_user_id: number | null;
  schedule_version: number;
  needs_review: boolean;
  review_reason: string | null;
  requests: TransferRequest[];
}

export interface ServiceInfo {
  slug: string;
  title: string;
  kind: string;
  details: Record<string, unknown>;
}

export interface FloorRooms {
  id: number;
  number: number;
  label: string;
  rooms: { id: number; number: string; type: string; capacity: number; status: string; guest: string | null; rate_text: string; beds: string[] }[];
}

export interface StaffRow {
  id: number;
  username: string;
  name: string;
  role: Role;
  team: string;
  active: boolean;
  all_floors: boolean;
  floor_ids: number[];
  supervised_teams: string[];
  notifications_enabled: boolean;
}

export interface EmailDelivery {
  id: number;
  kind: string;
  recipient: string;
  subject: string;
  status: string;
  error: string | null;
  sent_at: string | null;
  created_at: string;
  booking_reference: string | null;
  case_id: number | null;
  transfer_request_id: number | null;
}

export interface FloorInfo {
  id: number;
  number: number;
  label: string;
}
