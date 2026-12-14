-- In ra "x y" (tâm) của nút cần bấm trên cửa sổ cuộc gọi Zalo.
--   right : nghe máy (popup cuộc gọi đến: nút bên phải)
--   left  : từ chối (popup: nút bên trái) / cúp máy (cửa sổ đang gọi: nút ở giữa)
on run argv
	set side to item 1 of argv
	tell application "System Events"
		if not (exists process "ZaloCall") then error "Không có cuộc gọi Zalo nào"
		tell process "ZaloCall"
			set boxes to {}
			set midX to 0
			set bigW to 0
			repeat with w in windows
				try
					set {wx, wy} to position of w
					set {wsz, hsz} to size of w
					if wsz > bigW then
						set bigW to wsz
						set midX to wx + wsz / 2
					end if
				end try
				try
					set els to entire contents of w
					repeat with e in els
						try
							if role of e is "AXCheckBox" then
								set {x, y} to position of e
								set {ww, hh} to size of e
								log "checkbox at " & x & "," & y & " size " & ww & "x" & hh
								set end of boxes to {x, ((x + ww / 2) as integer), ((y + hh / 2) as integer)}
							end if
						end try
					end repeat
				end try
			end repeat
		end tell
	end tell
	if (count of boxes) = 0 then error "Không thấy nút trên cửa sổ cuộc gọi Zalo"
	set inCall to ((count of boxes) > 2)
	if inCall and side is "right" then error "Đang trong cuộc gọi rồi"
	set best to item 1 of boxes
	if inCall then
		-- đang gọi: nút cúp máy nằm giữa -> chọn nút có tâm gần tâm cửa sổ nhất
		log "đang gọi -> cúp máy (tâm cửa sổ x=" & midX & ")"
		repeat with b in boxes
			set d to (item 2 of b) - midX
			if d < 0 then set d to -d
			set dBest to (item 2 of best) - midX
			if dBest < 0 then set dBest to -dBest
			if d < dBest then set best to b
		end repeat
	else
		-- popup cuộc gọi đến: right = nút bên phải (nghe), left = nút bên trái (từ chối)
		repeat with b in boxes
			if (side is "right" and (item 1 of b) > (item 1 of best)) or (side is "left" and (item 1 of b) < (item 1 of best)) then set best to b
		end repeat
	end if
	return ((item 2 of best) as text) & " " & ((item 3 of best) as text)
end run
