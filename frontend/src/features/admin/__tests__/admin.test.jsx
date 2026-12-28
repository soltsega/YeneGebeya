import { fireEvent, render, screen, waitFor } from "@testing-library/react";

jest.mock("../../../ui/tokens.css", () => ({}));
jest.mock("../../../ui/ui.css", () => ({}));
jest.mock("../../../ui/Badge/Badge.css", () => ({}));
jest.mock("../../../ui/Button/Button.css", () => ({}));
jest.mock("../../../ui/Card/Card.css", () => ({}));
jest.mock("../../../ui/EmptyState/EmptyState.css", () => ({}));
jest.mock("../../../ui/FormField/FormField.css", () => ({}));
jest.mock("../../../ui/Layout/Layout.css", () => ({}));
jest.mock("../../../ui/Modal/Modal.css", () => ({}));
jest.mock("../admin.css", () => ({}));

jest.mock("../api", () => ({
  createReport: jest.fn(),
  listAdminReports: jest.fn(),
  getAdminReport: jest.fn(),
  removeReportedContent: jest.fn(),
  dismissAdminReport: jest.fn(),
  listAdminUsers: jest.fn(),
  suspendAdminUser: jest.fn(),
  reinstateAdminUser: jest.fn(),
  listAdminCategories: jest.fn(),
  addAdminCategory: jest.fn(),
  updateAdminCategory: jest.fn(),
  listAdminActions: jest.fn(),
}));

import * as api from "../api";
import { AdminDashboard } from "../AdminDashboard";
import { ReportButton } from "../ReportButton";

describe("Admin & Reports (N6)", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("ReportButton submits a report", async () => {
    api.createReport.mockResolvedValue({ id: 10, status: "open" });

    render(<ReportButton targetType="listing" targetId={42} isAuthenticated />);

    fireEvent.click(screen.getByRole("button", { name: "Report" }));
    fireEvent.click(screen.getByRole("button", { name: "Submit report" }));

    await waitFor(() => {
      expect(api.createReport).toHaveBeenCalledWith({
        target_type: "listing",
        target_id: 42,
        reason: "spam",
        details: null,
      });
    });
  });

  test("AdminDashboard loads reports queue and reviews a report", async () => {
    api.listAdminReports.mockResolvedValue({
      items: [
        {
          id: 5,
          target_type: "listing",
          target_id: 12,
          reason: "spam",
          details: "Repeated listing",
          status: "open",
          reporter: { id: 2, display_name: "Dawit", photo_url: null, area: "Bole" },
        },
      ],
      total: 1,
    });
    api.getAdminReport.mockResolvedValue({
      id: 5,
      target_type: "listing",
      target_id: 12,
      reason: "spam",
      details: "Repeated listing",
      status: "open",
      earlier_reports_on_target: 0,
      target_preview: {
        title: "Old Lamp",
        summary: "Test item",
        thumb_url: null,
        owner: { id: 3, display_name: "Seller", photo_url: null, area: "Yeka" },
      },
    });
    api.dismissAdminReport.mockResolvedValue({ id: 5, status: "dismissed" });

    render(<AdminDashboard />);

    expect(await screen.findByText(/listing #12/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Review" }));
    expect(await screen.findByText("Old Lamp")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Dismiss report" }));
    await waitFor(() => {
      expect(api.dismissAdminReport).toHaveBeenCalledWith(5);
    });
  });
});
