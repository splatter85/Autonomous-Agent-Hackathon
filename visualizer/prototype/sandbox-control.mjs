// Explicit unavailable state until the authorized sandbox controller is integrated.
export function mountSandboxControl({button,status}){
 button.disabled=true;
 button.textContent='Start sandbox jobs';
 status.textContent='Sandbox controller not connected';
 return {dispose(){}};
}
