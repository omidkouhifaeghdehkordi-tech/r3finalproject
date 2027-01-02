-- Links to files of the project do not work in a PDF. Show the path instead.
local function normal(path)
  path = path:gsub("#.*$", "")
  if path:sub(1, 3) == "../" then return path:sub(4) end
  return "docs/" .. path
end

function Link(link)
  local target = link.target
  if target:match("^https?://") or target:match("^#") then return nil end
  local text, path = pandoc.utils.stringify(link), normal(target)
  if path:sub(-#text) == text then return pandoc.Code(path) end
  local out = link.content
  out:extend({pandoc.Str(" ("), pandoc.Code(path), pandoc.Str(")")})
  return out
end

-- The charts are tall, so they may use most of a page. Trees get one size of text.
function Image(image)
  if image.src:match("benchmark") or image.src:match("protege_queries") then image.classes:insert("chart") end
  if image.src:match("/trees/") then image.classes:insert("tree") end
  return image
end
