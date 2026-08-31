function t = istrue(x)
%ISTRUE  Robust truthy test for a table column that may have been read as
%        numeric 0/1, logical, or the text "True"/"False" (depending on how
%        readtable parsed the CSV the Python pipeline wrote).
%
%   t = ISTRUE(x)   returns a logical column the same height as x.

    if islogical(x)
        t = x;
    elseif isnumeric(x)
        t = x ~= 0 & ~isnan(x);
    else
        s = string(x);
        t = strcmpi(s, "true") | s == "1";
    end
    t = logical(t(:));
end
