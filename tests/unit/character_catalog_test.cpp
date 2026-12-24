// SPDX-License-Identifier: GPL-3.0-or-later
#include "supertux/character_catalog.hpp"

#include <cstdlib>
#include <iostream>

namespace {

void check(bool condition, const char* message)
{
  if (!condition)
  {
    std::cerr << message << '\n';
    std::exit(EXIT_FAILURE);
  }
}

} // namespace

int main()
{
  using namespace CharacterCatalog;
  Preferences preferences;
  check(std::string_view(default_character().id) == "tux", "Default must remain Tux");
  check(default_character().release_ready, "Tux must be enabled");
  check(find("puff") != nullptr, "Puff must be registered");
  check(find("puff")->release_ready, "Puff prototype must be enabled for gameplay testing");
  check(std::string_view(find("puff")->sprite_path) == "images/creatures/puff/puff.sprite", "Puff sprite path must be stable");
  check(find("unknown") == nullptr, "Unknown IDs must not resolve");
  check(&preferences.requested(0) == &default_character(), "P1 defaults to Tux");
  check(&preferences.requested(1) == &default_character(), "P2 defaults to Tux");
  check(preferences.set_requested(1, "puff"), "Known ID should be retained");
  check(std::string_view(preferences.requested(1).id) == "puff", "P2 preference was lost");
  check(&preferences.requested(0) == &default_character(), "P2 preference changed P1");
  check(preferences.entries().size() == 1, "Only non-default preferences must be serialized");
  check(!preferences.set_requested(-1, "puff"), "Negative slot should be rejected");
  check(!preferences.set_requested(1, "unknown"), "Unknown ID should be rejected");
  check(&preferences.requested(1) == &default_character(), "Unknown ID should fall back to Tux");
  check(preferences.set_requested(3, "puff"), "Native four-player mode must remain supported");
  check(preferences.set_requested(3, "tux"), "Tux should be selectable");
  check(preferences.entries().empty(), "Default preference should erase override");
  preferences.set_requested(0, "puff");
  preferences.set_requested(1, "puff");
  check(preferences.entries().size() == 2, "Same character can be requested by both slots");
  preferences.clear();
  check(preferences.entries().empty(), "Config reload must clear old preferences");
  return EXIT_SUCCESS;
}
