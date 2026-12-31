import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { AuthProvider } from '@/auth/AuthProvider'
import { RequireRole } from '@/auth/RequireRole'
import { ScrollToTop } from '@/components/layout/ScrollToTop'
import { TravelerShell } from '@/components/layout/TravelerShell'
import { ToastProvider } from '@/components/ui/Toast'
import { AuthPage } from '@/features/auth/AuthPage'
import { ForgotPasswordPage, ResetPasswordPage, VerifyEmailPage } from '@/features/auth/EmailLinkPages'
import { NotFoundPage } from '@/features/NotFoundPage'
import { BuildPage } from '@/features/plan/BuildPage'
import { PlanProvider } from '@/features/plan/PlanContext'
import { BudgetStep } from '@/features/plan/steps/BudgetStep'
import { DestinationsStep } from '@/features/plan/steps/DestinationsStep'
import { InterestsStep } from '@/features/plan/steps/InterestsStep'
import { LengthStep } from '@/features/plan/steps/LengthStep'
import { CompanyShell } from '@/features/company/CompanyShell'
import { CompanySignUpPage } from '@/features/company/CompanySignUpPage'
import { DashboardPage } from '@/features/company/DashboardPage'
import { OfferFormPage } from '@/features/company/OfferFormPage'
import { OffersPage } from '@/features/company/OffersPage'
import { ProfilePage } from '@/features/company/ProfilePage'
import { BookingsPage as CompanyBookingsPage } from '@/features/company/BookingsPage'
import { SharedTripPage } from '@/features/shared/SharedTripPage'
import { MyTripsPage } from '@/features/trips/MyTripsPage'
import { ChatPage } from '@/features/chat/ChatPage'
import { SummaryPage } from '@/features/summary/SummaryPage'
import { AdminShell } from '@/features/admin/AdminShell'
import { AccountPage } from '@/features/account/AccountPage'
import { PRIVACY, REFUNDS, TERMS } from '@/features/legal/content'
import { LegalPage } from '@/features/legal/LegalPage'
import { ActivityPage } from '@/features/admin/ActivityPage'
import { AiQualityPage } from '@/features/admin/AiQualityPage'
import { CatalogPage } from '@/features/admin/CatalogPage'
import { CompaniesPage } from '@/features/admin/CompaniesPage'
import { HotelsPage as AdminHotelsPage } from '@/features/admin/HotelsPage'
import { OverviewPage } from '@/features/admin/OverviewPage'
import { PlacesPage } from '@/features/admin/PlacesPage'
import { BookingsPage as AdminBookingsPage } from '@/features/admin/BookingsPage'
import { ReadyTripsPage } from '@/features/admin/ReadyTripsPage'
import { CompanyPage } from '@/features/companies/CompanyPage'
import { HotelsPage } from '@/features/hotels/HotelsPage'
import { HotelPage } from '@/features/hotels/HotelPage'
import { BookingsPage } from '@/features/bookings/BookingsPage'
import { BookingPage } from '@/features/bookings/BookingPage'
import { PayPage } from '@/features/bookings/PayPage'
import { MyScansPage } from '@/features/scan/MyScansPage'
import { PlacePage } from '@/features/scan/PlacePage'
import { ScanPage } from '@/features/scan/ScanPage'
import { TripHome } from '@/features/trips/TripHome'
import { TripLayout } from '@/features/trips/TripLayout'
import { WelcomePage } from '@/features/welcome/WelcomePage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // client errors (404, 403…) won't fix themselves; retry only network and server errors
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status < 500),
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter>
            <ScrollToTop />
            <Routes>
              <Route path="/" element={<WelcomePage />} />
              <Route path="/sign-in" element={<AuthPage mode="sign-in" />} />
              <Route path="/sign-up" element={<AuthPage mode="sign-up" />} />
              <Route path="/verify-email" element={<VerifyEmailPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/shared/:token" element={<SharedTripPage />} />
              <Route path="/privacy" element={<LegalPage doc={PRIVACY} />} />
              <Route path="/terms" element={<LegalPage doc={TERMS} />} />
              <Route path="/refunds" element={<LegalPage doc={REFUNDS} />} />
              <Route path="/companies/:companyId" element={<CompanyPage />} />

              {/* Planning works without an account; building the trip asks to sign in. */}
              <Route
                path="/plan"
                element={
                  <PlanProvider>
                    <Outlet />
                  </PlanProvider>
                }
              >
                <Route index element={<Navigate to="interests" replace />} />
                <Route path="interests" element={<InterestsStep />} />
                <Route path="budget" element={<BudgetStep />} />
                <Route path="length" element={<LengthStep />} />
                <Route path="destinations" element={<DestinationsStep />} />
                <Route path="build" element={<BuildPage />} />
              </Route>

              <Route
                element={
                  <RequireRole role="traveler">
                    <TravelerShell />
                  </RequireRole>
                }
              >
                <Route path="/trips" element={<MyTripsPage />} />
                <Route path="/scan" element={<ScanPage />} />
                <Route path="/scans" element={<MyScansPage />} />
                <Route path="/account" element={<AccountPage />} />
                <Route path="/places/:placeId" element={<PlacePage />} />
                <Route path="/hotels" element={<HotelsPage />} />
                <Route path="/hotels/:hotelId" element={<HotelPage />} />
                <Route path="/bookings" element={<BookingsPage />} />
                <Route path="/bookings/:bookingId" element={<BookingPage />} />
                <Route path="/trips/:tripId" element={<TripLayout />}>
                  <Route index element={<TripHome />} />
                  <Route path="chat" element={<ChatPage />} />
                  <Route path="scan" element={<ScanPage />} />
                  <Route path="places/:placeId" element={<PlacePage />} />
                  <Route path="hotels" element={<HotelsPage />} />
                  <Route path="hotels/:hotelId" element={<HotelPage />} />
                  <Route path="summary" element={<SummaryPage />} />
                </Route>
              </Route>

              <Route
                path="/pay/:paymentId"
                element={
                  <RequireRole role="traveler">
                    <PayPage />
                  </RequireRole>
                }
              />

              <Route path="/partner/sign-up" element={<CompanySignUpPage />} />
              <Route
                path="/company"
                element={
                  <RequireRole role="company">
                    <CompanyShell />
                  </RequireRole>
                }
              >
                <Route index element={<DashboardPage />} />
                <Route path="offers" element={<OffersPage />} />
                <Route path="offers/new" element={<OfferFormPage />} />
                <Route path="offers/:offerId/edit" element={<OfferFormPage />} />
                <Route path="bookings" element={<CompanyBookingsPage />} />
                <Route path="profile" element={<ProfilePage />} />
              </Route>
              <Route
                path="/admin"
                element={
                  <RequireRole role="admin">
                    <AdminShell />
                  </RequireRole>
                }
              >
                <Route index element={<OverviewPage />} />
                <Route path="companies" element={<CompaniesPage />} />
                <Route path="hotels" element={<AdminHotelsPage />} />
                <Route path="places" element={<PlacesPage />} />
                <Route path="catalog" element={<CatalogPage />} />
                <Route path="bookings" element={<AdminBookingsPage />} />
                <Route path="ready-trips" element={<ReadyTripsPage />} />
                <Route path="ai" element={<AiQualityPage />} />
                <Route path="activity" element={<ActivityPage />} />
              </Route>
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}
