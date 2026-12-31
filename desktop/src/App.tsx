import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AppLayout } from "./layouts/AppLayout";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { TicketsPage } from "./pages/TicketsPage";
import { EmployeesPage } from "./pages/EmployeesPage";
import { AssetsPage } from "./pages/AssetsPage";
import { TechniciansPage } from "./pages/TechniciansPage";
import { SoftwarePage } from "./pages/SoftwarePage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { ReportsPage } from "./pages/ReportsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ToastViewport } from "./components/ui";
import { useAuthStore, useUIStore } from "./store/useAppStore";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ActiveWorkspace() {
  const { activeSection } = useUIStore();
  switch (activeSection) {
    case "overview":
      return <OverviewPage />;
    case "tickets":
      return <TicketsPage />;
    case "employees":
      return <EmployeesPage />;
    case "assets":
      return <AssetsPage />;
    case "technicians":
      return <TechniciansPage />;
    case "software":
      return <SoftwarePage />;
    case "monitoring":
      return <MonitoringPage />;
    case "reports":
      return <ReportsPage />;
    case "audit":
      return <AuditLogsPage />;
    case "settings":
      return <SettingsPage />;
    default:
      return <OverviewPage />;
  }
}

export function App() {
  const { accessToken, user } = useAuthStore();
  return (
    <QueryClientProvider client={queryClient}>
      {accessToken && user ? (
        <AppLayout>
          <ActiveWorkspace />
        </AppLayout>
      ) : (
        <LoginPage />
      )}
      <ToastViewport />
    </QueryClientProvider>
  );
}

export default App;
