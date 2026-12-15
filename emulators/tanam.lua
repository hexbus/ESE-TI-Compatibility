-- Tanam ROM/RAM cartridge board for MAME's "pyuuta" driver.
-- SPDX-FileCopyrightText: 2026 hexbus
-- SPDX-License-Identifier: Apache-2.0
--
-- MAME has no Tanam board, so this script supplies one: cartridge ROM at
-- >4000->5FFF and >8000->BFFF, and RAM at >6000->7FFF and >C000->DFFF.
-- It also turns on the TMS9995 automatic wait state that a real Tutor uses.
--
-- Set TANAM_CART to a 64 KiB Tanam image, then run:
--   mame pyuuta -rompath roms -autoboot_script tanam.lua -autoboot_delay 0

local path = os.getenv("TANAM_CART")
if not path then error("Set TANAM_CART to the 64 KiB Tanam cartridge image.") end
local file = io.open(path, "rb")
if not file then error("Cannot open " .. path) end
local image = file:read("*a")
file:close()
if #image ~= 65536 then
    error(string.format("%s is %d bytes; expected 65536.", path, #image))
end

local cpu = manager.machine.devices[":maincpu"]
local bus = cpu.spaces["program"]
-- MAME removes a tap when its handle is collected, so keep them global.
tanam_taps = {}

local function rom(first, last, offset)
    tanam_taps[#tanam_taps + 1] = bus:install_read_tap(first, last, "tanam_rom",
        function(address) return image:byte(address - first + offset + 1) end)
end

local function ram(first, last)
    local data = {}
    tanam_taps[#tanam_taps + 1] = bus:install_read_tap(first, last, "tanam_ram_r",
        function(address) return data[address] or 0xa5 end)
    tanam_taps[#tanam_taps + 1] = bus:install_write_tap(first, last, "tanam_ram_w",
        function(address, value) data[address] = value end)
end

rom(0x4000, 0x5fff, 0x4000)
rom(0x8000, 0xbfff, 0x0000)
ram(0x6000, 0x7fff)
ram(0xc000, 0xdfff)

local wait_state = os.getenv("TANAM_NO_WAIT") ~= "1"
if wait_state then
    for name, id in pairs(cpu.items) do
        if name:find("m_auto_wait") then tanam_wait_item = emu.item(id) end
    end
    if tanam_wait_item then
        tanam_wait_item:write(0, 1)
        -- A reset clears the setting, so restore it every frame.
        tanam_frame = emu.add_machine_frame_notifier(function() tanam_wait_item:write(0, 1) end)
    else
        emu.print_warning("Tanam: no wait-state control in this MAME; games will run too fast.")
    end
end
emu.print_info("Tanam board: " .. path .. (wait_state and " (wait states on)" or " (wait states off)"))
