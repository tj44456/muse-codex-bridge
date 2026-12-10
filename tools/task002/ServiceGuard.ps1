# Pure allowlist helpers. No UI, file, process or network side effects.
function Test-ServiceAddress([string]$Service,[string]$Address){
 $hosts=@{
  Netflix=@('netflix.com','www.netflix.com');Prime=@('primevideo.com','www.primevideo.com','www.amazon.com');Disney=@('disneyplus.com','www.disneyplus.com');Hulu=@('hulu.com','www.hulu.com');MoviesAnywhere=@('moviesanywhere.com','www.moviesanywhere.com');Fandango=@('athome.fandango.com','www.vudu.com','vudu.com')
 }
 if(-not $hosts.ContainsKey($Service)){return $false}
 $uri=$null
 if(-not [Uri]::TryCreate($Address,[UriKind]::Absolute,[ref]$uri)){return $false}
 return ($uri.Scheme -ceq 'https' -and $uri.IsDefaultPort -and -not $uri.UserInfo -and $uri.DnsSafeHost -cin $hosts[$Service])
}
function Test-ServiceReport([string]$Service,[string]$Report){
 $m=[regex]::Matches($Report,'(?m)^Site origin: ([^\r\n]+)\r?$')
 return ($m.Count -eq 1 -and (Test-ServiceAddress $Service $m[0].Groups[1].Value))
}
