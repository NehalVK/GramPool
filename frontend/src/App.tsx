import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { FullPageLoader, Unreachable } from "@/components/common";
import { AuthProvider, HOME, useAuth, type Role } from "@/lib/auth";
import SignIn from "@/pages/SignIn";

const Setup = lazy(() => import("@/pages/Setup"));
const PayLink = lazy(() => import("@/pages/PayLink"));
const BuyerApp = lazy(() => import("@/pages/buyer/BuyerApp"));
const HelperApp = lazy(() => import("@/pages/helper/HelperApp"));
const SellerApp = lazy(() => import("@/pages/seller/SellerApp"));
const HubApp = lazy(() => import("@/pages/hub/HubApp"));
const AdminApp = lazy(() => import("@/pages/admin/AdminApp"));
const Check = lazy(() => import("@/pages/Check"));


/** The front page: only sign-in. While the site loads, a small truck drives across. */
function Entry() {
  const { ready, me, unreachable } = useAuth();
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setShown(true), 1100);
    return () => clearTimeout(id);
  }, []);
  if (!ready || !shown) return <FullPageLoader />;
  if (me) return <Navigate to={me.needs.length ? "/setup" : HOME[me.role]} replace />;
  if (unreachable) return <Unreachable />;
  return <SignIn />;
}

function Only({ role, children }: { role: Role | Role[]; children: ReactNode }) {
  const { ready, me, unreachable } = useAuth();
  const loc = useLocation();
  if (!ready) return <FullPageLoader />;
  if (!me && unreachable) return <Unreachable />;
  if (!me) return <Navigate to="/" replace state={{ from: loc.pathname }} />;
  if (me.needs.length) return <Navigate to="/setup" replace />;
  const roles = Array.isArray(role) ? role : [role];
  if (!roles.includes(me.role)) return <Navigate to={HOME[me.role]} replace />;
  return <>{children}</>;
}

function SetupGate() {
  const { ready, me, unreachable } = useAuth();
  if (!ready) return <FullPageLoader />;
  if (!me && unreachable) return <Unreachable />;
  if (!me) return <Navigate to="/" replace />;
  if (!me.needs.length) return <Navigate to={HOME[me.role]} replace />;
  return <Setup />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<FullPageLoader />}>
          <Routes>
            <Route path="/" element={<Entry />} />
            <Route path="/setup" element={<SetupGate />} />
            <Route path="/pay/:token" element={<PayLink />} />
            <Route path="/buyer/*" element={<Only role="buyer"><BuyerApp /></Only>} />
            <Route path="/helper/*" element={<Only role="helper"><HelperApp /></Only>} />
            <Route path="/seller/*" element={<Only role="seller"><SellerApp /></Only>} />
            <Route path="/hub/*" element={<Only role="hub"><HubApp /></Only>} />
            <Route path="/admin/*" element={<Only role="admin"><AdminApp /></Only>} />
            <Route path="/check/:runId?" element={<Only role={["buyer", "helper", "hub", "admin"]}><Check /></Only>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
      <Toaster position="top-center" richColors closeButton toastOptions={{ style: { fontSize: "1rem" } }} />
    </AuthProvider>
  );
}
