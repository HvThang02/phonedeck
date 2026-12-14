-- In ra "x y" (tâm) của nút cần bấm trên cửa sổ cuộc gọi Zalo.
--   right : nghe máy (popup cuộc gọi đến: nút bên phải)
--   left  : từ chối (popup: nút bên trái) / cúp máy (cửa sổ đang gọi: nút ngoài cùng bên phải)
on run argv
	set side to item 1 of argv
	tell application "System Events"
		if not (exists process "ZaloCall") then error "Không có cuộc gọi Zalo nào"
		tell process "ZaloCall"
			set boxes to {}
			repeat with w in windows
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
	-- popup cuộc gọi đến: right = lớn nhất x, left = nhỏ nhất x
	-- đang gọi: cúp máy = nút ngoài cùng bên phải
	set wantMax to (side is "right") or inCall
	set best to item 1 of boxes
	repeat with b in boxes
		if (wantMax and (item 1 of b) > (item 1 of best)) or ((not wantMax) and (item 1 of b) < (item 1 of best)) then set best to b
	end repeat
	if inCall then log "đang gọi -> cúp máy"
	return ((item 2 of best) as text) & " " & ((item 3 of best) as text)
end run
