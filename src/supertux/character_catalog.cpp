// SPDX-License-Identifier: GPL-3.0-or-later
#include "supertux/character_catalog.hpp"

#include <exception>

#include "sprite/sprite.hpp"
#include "sprite/sprite_manager.hpp"
#include "util/log.hpp"

namespace CharacterCatalog {

bool
is_available(const Definition& character)
{
  // Preserve the original Tux loading path and behavior.
  if (&character == &default_character())
    return true;
  if (!character.release_ready || !SpriteManager::current())
    return false;

  try
  {
    const auto candidate = SpriteManager::current()->create(character.sprite_path);
    if (!candidate->load_successful())
      return false;

    const auto reference = SpriteManager::current()->create(default_character().sprite_path);
    return reference->load_successful() && candidate->has_all_actions_from(*reference);
  }
  catch (const std::exception& err)
  {
    log_warning << "Cannot load playable character " << character.id
                << ": " << err.what() << std::endl;
    return false;
  }
}

const Definition&
resolve(const Definition& requested)
{
  return is_available(requested) ? requested : default_character();
}

const Definition&
next_available(const Definition& current)
{
  std::size_t index = 0;
  for (std::size_t i = 0; i < characters.size(); ++i)
  {
    if (&characters[i] == &current)
    {
      index = i;
      break;
    }
  }

  for (std::size_t offset = 1; offset <= characters.size(); ++offset)
  {
    const auto& candidate = characters[(index + offset) % characters.size()];
    if (is_available(candidate))
      return candidate;
  }

  return default_character();
}

} // namespace CharacterCatalog
