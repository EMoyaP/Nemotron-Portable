ARG BASE
FROM ${BASE}
WORKDIR /fixture
COPY Smoke.csproj ./
RUN mkdir -p /opt/ugia/nuget-feed && dotnet restore --use-lock-file --packages /fixture/packages --source https://api.nuget.org/v3/index.json -p:NuGetAudit=false && cp packages.lock.json /opt/ugia/dotnet-smoke.lock.json && find /fixture/packages -name '*.nupkg' -type f -exec cp {} /opt/ugia/nuget-feed/ \; && chmod -R a+rX /opt/ugia && rm -rf /fixture/packages /fixture/obj
