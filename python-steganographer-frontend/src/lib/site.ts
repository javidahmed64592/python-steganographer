/** What differs between the sites in the components they share. */
export const site = {
  name: "Python Steganographer",
  description: "Hides messages in images, and reads them back.",
  /** Shown in the footer, as if the server was started in a terminal. */
  prompt: "python@steganographer:~$",
  command: "uv run python-steganographer",
  /** The first page is the one that "/" opens. */
  navItems: [{ name: "Home", href: "/home" }],
};
