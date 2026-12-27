-- Chapter numbers are part of the title in this manuscript.
-- Keep them in the page, the navigation bar and both tables of contents.
function Header(heading)
  heading.classes:insert("unnumbered")
  return heading
end
