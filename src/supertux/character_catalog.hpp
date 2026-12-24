// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <array>
#include <cstddef>
#include <map>
#include <string>
#include <string_view>

namespace CharacterCatalog {

struct Definition
{
  const char* id;
  const char* name;
  const char* sprite_path;
  bool release_ready;
};

// IDs are stable config values, not translated names or controller IDs.
// Enable a character only after its complete static animation contract is verified.
// Puff is enabled for experimental gameplay testing on the development branch.
inline constexpr std::array<Definition, 2> characters {{
  {"tux", "Tux", "images/creatures/tux/tux.sprite", true},
  {"puff", "Puff", "images/creatures/puff/puff.sprite", true}
}};

inline constexpr const Definition& default_character()
{
  return characters.front();
}

inline constexpr const Definition* find(std::string_view id)
{
  for (const auto& character : characters)
  {
    if (id == character.id)
      return &character;
  }
  return nullptr;
}

/** Preferences belong to numeric player slots, not physical controllers.
 *  A known but unreleased character can be retained in config without spawning it.
 */
class Preferences final
{
public:
  const Definition& requested(int player_id) const
  {
    const auto it = m_requested.find(player_id);
    if (it != m_requested.end())
    {
      if (const auto* character = find(it->second))
        return *character;
    }
    return default_character();
  }

  bool set_requested(int player_id, std::string_view id)
  {
    if (player_id < 0)
      return false;

    const auto* character = find(id);
    if (!character || character == &default_character())
      m_requested.erase(player_id);
    else
      m_requested[player_id] = character->id;
    return character != nullptr;
  }

  void clear() { m_requested.clear(); }
  const std::map<int, std::string>& entries() const { return m_requested; }

private:
  std::map<int, std::string> m_requested;
};

// Resource-dependent operations, called after the sprite manager is initialized.
bool is_available(const Definition& character);
const Definition& resolve(const Definition& requested);
const Definition& next_available(const Definition& current);

} // namespace CharacterCatalog
