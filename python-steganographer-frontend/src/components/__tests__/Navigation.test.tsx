import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { usePathname } from "next/navigation";
import React from "react";

import Navigation from "@/components/Navigation";
import { getAuthEnabled } from "@/lib/api";
import { site } from "@/lib/site";

jest.mock("next/link", () => {
  const MockLink = ({
    children,
    href,
    ...props
  }: {
    children: React.ReactNode;
    href: string;
    [key: string]: unknown;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  );
  MockLink.displayName = "MockLink";
  return MockLink;
});

jest.mock("next/navigation", () => ({ usePathname: jest.fn() }));

jest.mock("../../lib/api", () => ({
  useHealthStatus: jest.fn(() => "online"),
  getAuthEnabled: jest.fn(),
}));

const mockUsePathname = usePathname as jest.Mock;
const mockGetAuthEnabled = getAuthEnabled as jest.Mock;

const firstItem = site.navItems[0]!;

/** Renders the navigation, and waits until it knows whether there is a login. */
async function renderNavigation(authEnabled = false, suffix?: React.ReactNode) {
  mockGetAuthEnabled.mockResolvedValue({ auth_enabled: authEnabled });
  render(<Navigation titleSuffix={suffix} />);
  await waitFor(() => expect(mockGetAuthEnabled).toHaveBeenCalled());
  await React.act(async () => {});
}

/** Gets an item's links: one in the bar, and one in the menu for small screens. */
function getLinks(name: string) {
  return screen.getAllByRole("link", { name });
}

function getMenu() {
  return screen.getByRole("navigation").querySelectorAll(".lg\\:hidden")[1];
}

describe("Navigation", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockUsePathname.mockReturnValue("/");
  });

  it("shows the site's name", async () => {
    await renderNavigation();
    expect(screen.getByText(site.name)).toBeInTheDocument();
  });

  it("shows a suffix after the site's name", async () => {
    await renderNavigation(false, <span>suffix</span>);
    expect(screen.getByText("suffix")).toBeInTheDocument();
  });

  it("links to every page, in the bar and in the menu", async () => {
    await renderNavigation();
    for (const { name, href } of site.navItems) {
      const links = getLinks(name);
      expect(links).toHaveLength(2);
      links.forEach(link => expect(link).toHaveAttribute("href", href));
    }
  });

  it.each(["/", firstItem.href, `${firstItem.href}/`])(
    "highlights the first page at %s",
    async pathname => {
      mockUsePathname.mockReturnValue(pathname);
      await renderNavigation();
      getLinks(firstItem.name).forEach(link =>
        expect(link).toHaveClass("font-bold", "text-border-accent")
      );
    }
  );

  it("highlights nothing on other pages", async () => {
    mockUsePathname.mockReturnValue("/other");
    await renderNavigation();
    for (const { name } of site.navItems) {
      getLinks(name).forEach(link => expect(link).not.toHaveClass("font-bold"));
    }
  });

  it("opens and closes the menu", async () => {
    await renderNavigation();
    const button = screen.getByRole("button", { name: /Open main menu/ });
    expect(getMenu()).toHaveClass("hidden");
    expect(button).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(button);
    expect(getMenu()).toHaveClass("block");
    expect(button).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(button);
    expect(getMenu()).toHaveClass("hidden");
  });

  it("closes the menu when a page is picked", async () => {
    await renderNavigation();
    fireEvent.click(screen.getByRole("button", { name: /Open main menu/ }));
    fireEvent.click(getLinks(firstItem.name)[1]!);
    expect(getMenu()).toHaveClass("hidden");
  });

  it("only offers to log out when there is a login", async () => {
    await renderNavigation(false);
    expect(screen.queryByText("Logout")).not.toBeInTheDocument();
  });

  it("logs out", async () => {
    const fetchMock = jest.fn().mockResolvedValue({});
    global.fetch = fetchMock;
    await renderNavigation(true);

    fireEvent.click((await screen.findAllByText("Logout"))[0]!);
    expect(fetchMock).toHaveBeenCalledWith("/api/logout", {
      method: "POST",
      credentials: "include",
    });
  });
});
