const Footer = () => {
  return (
    <footer className="footer bottom-0 left-0 right-0 fixed sm:footer-horizontal bg-orange-500 border-t border-black-200 shadow-sm items-center p-2">
  <aside className="grid-flow-col items-center">
    <p>Copyright © {new Date().getFullYear()} - All right reserved</p>
  </aside>
  <div className="grid-flow-col gap-4 md:place-self-center md:justify-self-end">
      <img src="src/assets/national_rail.png" alt="National Rail Logo" width="42" height="24"/>
  </div>
</footer>
  )
}

export default Footer;
