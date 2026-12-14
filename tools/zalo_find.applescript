-- In ra "x y" (tâm) của nút trên popup cuộc gọi Zalo. Tham số: left | right
on run argv
	set side to item 1 of argv
	tell application "System Events"
		if not (exists process "ZaloCall") then error "Không có cuộc gọi Zalo nào"
		tell process "ZaloCall"
			set bestX to missing value
			set bestC to missing value
			repeat with w in windows
				try
					set els to entire contents of w
					repeat with e in els
						try
							if role of e is "AXCheckBox" then
								set {x, y} to position of e
								set {ww, hh} to size of e
								log "checkbox at " & x & "," & y & " size " & ww & "x" & hh
								if bestX is missing value or (side is "right" and x > bestX) or (side is "left" and x < bestX) then
									set bestX to x
									set bestC to ((x + ww / 2) as integer) & " " & ((y + hh / 2) as integer)
								end if
							end if
						end try
					end repeat
				end try
			end repeat
			if bestC is missing value then error "Không thấy nút trên cửa sổ cuộc gọi Zalo"
			return (item 1 of bestC as text) & " " & (item 3 of bestC as text)
		end tell
	end tell
end run
