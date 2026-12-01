import type { ReactElement } from "react";
import BookingDetail from "./reception/BookingDetail";
import Bookings from "./reception/Bookings";
import { CheckIn, CheckOut } from "./reception/CheckInOut";
import Leads from "./reception/Leads";
import Today from "./reception/Today";
import DeliverItem from "./objects/DeliverItem";
import FoundItems from "./objects/FoundItems";
import LostCaseDetail from "./objects/LostCaseDetail";
import LostCases from "./objects/LostCases";
import ManualReview from "./objects/ManualReview";
import RegisterFound from "./objects/RegisterFound";
import Preferences from "./staff/Preferences";
import TaskBoard from "./staff/TaskBoard";
import TaskDetail from "./staff/TaskDetail";
import Emails from "./admin/Emails";
import GlobalTask from "./admin/GlobalTask";
import Menu from "./admin/Menu";
import Rooms from "./admin/Rooms";
import Services from "./admin/Services";
import Staff from "./admin/Staff";
import Combis from "./transfers/Combis";
import MyTrips from "./transfers/MyTrips";
import RunConfirm from "./transfers/RunConfirm";
import RunConsult from "./transfers/RunConsult";
import RunReschedule from "./transfers/RunReschedule";
import Transfers from "./transfers/Transfers";

// Mapa pantalla → ruta (Sxx del Figma).
export const ROUTES: { path: string; element: ReactElement }[] = [
  { path: "/hoy", element: <Today /> }, // S02
  { path: "/reservas", element: <Bookings /> }, // S03
  { path: "/reservas/:id", element: <BookingDetail /> }, // S04
  { path: "/reservas/:id/check-in", element: <CheckIn /> }, // S05
  { path: "/reservas/:id/check-out", element: <CheckOut /> }, // S06
  { path: "/hallazgos", element: <FoundItems /> }, // S07
  { path: "/hallazgos/nuevo", element: <RegisterFound /> }, // S08
  { path: "/reclamos", element: <LostCases /> }, // S09
  { path: "/reclamos/:id", element: <LostCaseDetail /> }, // S10
  { path: "/reclamos/:id/entrega", element: <DeliverItem /> }, // S11
  { path: "/oportunidades", element: <Leads /> }, // S12
  { path: "/reclamos/:id/revision", element: <ManualReview /> }, // S32
  { path: "/tareas", element: <TaskBoard /> }, // S13 limpieza · S35 mantenimiento
  { path: "/cocina", element: <TaskBoard /> }, // S15
  { path: "/entregas", element: <TaskBoard /> }, // S16
  { path: "/tareas/:id", element: <TaskDetail /> }, // S14 · S30 · S31 · S36 · S37
  { path: "/preferencias", element: <Preferences /> }, // S17
  { path: "/traslados", element: <Transfers /> }, // S18
  { path: "/combis", element: <Combis /> }, // S19
  { path: "/combis/:id", element: <RunConfirm /> }, // S20
  { path: "/viajes", element: <MyTrips /> }, // S21
  { path: "/traslados/salidas/:id", element: <RunConsult /> }, // S29
  { path: "/combis/:id/reprogramar", element: <RunReschedule /> }, // S33
  { path: "/menu", element: <Menu /> }, // S22
  { path: "/servicios", element: <Services /> }, // S23
  { path: "/habitaciones", element: <Rooms /> }, // S24
  { path: "/personal", element: <Staff /> }, // S25
  { path: "/correos", element: <Emails /> }, // S28
  { path: "/tarea-global", element: <GlobalTask /> }, // S34
];
