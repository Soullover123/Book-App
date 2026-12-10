import flet as ft
import os
import asyncio
import supabase
import dotenv
import flet_secure_storage as fss
import requests
import flet_charts as fcr
import uuid
from config import SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, API_KEY


user_value=None
password_value=None

email=""

path=os.path.abspath(
    os.path.join(os.path.dirname(__file__), os.pardir)
    )

env_file=os.path.join(path, ".env")
dotenv.load_dotenv(env_file)


ACCESS_KEY = "fly_book.auth.access_token"
REFRESH_KEY = "fly_book.auth.refresh_token"

logged_in=False

def client_create(page):
    if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_PUBLISHABLE_KEY"):
        supabase_client=supabase.create_client(
            os.getenv("SUPABASE_URL"),
            os.getenv("SUPABASE_PUBLISHABLE_KEY")
        )
        return supabase_client

    elif SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY and API_KEY:
        supabase_client=supabase.create_client(
            SUPABASE_URL,
            SUPABASE_PUBLISHABLE_KEY
        )
        return supabase_client

    else:
        page.show_dialog(
            ft.Banner(
                leading=ft.Icon(icon=ft.Icons.ERROR),
                content=ft.Text("Error, when fetching enviroment keys.", color=ft.Colors.RED),
                actions=[
                    ft.TextButton("Dismiss", on_click=lambda: page.pop_dialog())
                ]
            )
        )


async def get_books(url, parameters):
    try:
        book = await asyncio.to_thread(requests.get, url, params=parameters, timeout=15)
        book.raise_for_status()
        return book.json()
    except Exception as exception:
        print(exception)
        return {}


def Statistics(page, user_info):

    def Colors():
        colors_list=[
            ft.Colors.GREEN,
            ft.Colors.BLUE,
            ft.Colors.RED,
            ft.Colors.ORANGE,
            ft.Colors.YELLOW,
            ft.Colors.AMBER
        ]
        
        return colors_list[hash(str(uuid.uuid4())) % len(colors_list)]

    secure_storage=fss.SecureStorage()

    client=client_create(page)

    async def User_Loads():
        access_key=await secure_storage.get(ACCESS_KEY)
        refresh_key=await secure_storage.get(REFRESH_KEY)

        if not access_key or not refresh_key:
            info=await asyncio.to_thread(client.auth.sign_in_with_password, {"email": user_info["user_name"], "password": user_info["password"]})
        else:
            info=await asyncio.to_thread(client.auth.set_session, access_token=access_key, refresh_token=refresh_key)
        
        email=info.user.email
        if info:
            books_saved=await asyncio.to_thread(client.table("Saved Books").select("finished").eq("user_name", email).execute)
            books_finished=[books.get("finished") for books in books_saved.data if books.get("finished", False)]
            books_saved=[books.get("finished") for books in books_saved.data]
            section_saved.value=len(books_saved)-len(books_finished)
            section_saved.title=f"Saved:  \n {len(books_saved)-len(books_finished)}"
            section_finished.value=len(books_finished)
            section_finished.title=f"Finished: \n {len(books_finished)}"
            page.update()

    section_finished=fcr.PieChartSection(
        value=0,
        title="",
        color=Colors()
    )
    section_saved=fcr.PieChartSection(
            value=0,
            title="",
            color=Colors()

        )

    statistics_show=ft.SafeArea(
        content=ft.ResponsiveRow(
            controls=[
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda: ft.context.page.navigate("/home"))
                        ]
                    )
                , col={
                    ft.ResponsiveRowBreakpoint.MD: 3,
                    ft.ResponsiveRowBreakpoint.LG: 12
                }),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            fcr.PieChart(sections=[
                                section_finished,
                                section_saved
                            ])
                        ]
                    )
                , col={
                    ft.ResponsiveRowBreakpoint.MD: 9,
                    ft.ResponsiveRowBreakpoint.LG: 12

                })
            ]
        )
    )

    asyncio.create_task(User_Loads())
    return statistics_show

def Library(page, user_info):

    secure_storage=fss.SecureStorage()

    async def launch_url(url):
        ft.UrlLauncher().launch_url(url=url)
    async def Remove_Book(book_name, container, book_grid, access_key):
        info=await asyncio.to_thread(lambda: client.table("Saved Books").delete().eq("user_name", access_key).eq("book_name", book_name))
        book_grid.controls.remove(container)
        page.update()

    async def Book_Finish(event: ft.Event[ft.Checkbox], book_id):
        await asyncio.to_thread(client.table("Saved Books").update({"book_name": book_id, "finished": event.data}).eq("book_name", book_id).execute)
        

    client=client_create(page)

    async def User_Load():
    
        try:
            access_key=await secure_storage.get(ACCESS_KEY)
            refresh_key=await secure_storage.get(REFRESH_KEY)
            if not access_key or not refresh_key:
                info=await asyncio.to_thread(client.auth.sign_in_with_password, {"email": user_info["user_name"], "password": user_info["password"]})
            else:
                info=await asyncio.to_thread(client.auth.set_session, access_token=access_key, refresh_token=refresh_key)
            
            email=info.user.email
            if info:
                table=client.table("Saved Books")
                response=table.select("*").eq("user_name", email).execute()

                if response:
                    for rows in response.data:
                        book_loads=await get_books(url=f"https://api.bigbookapi.com/{rows["book_name"]}", parameters={"api-key": os.getenv("API_KEY") if os.getenv("API_KEY") else API_KEY})

                        id_book=book_loads.get("id", "Unindentified")
                        title=book_loads.get("title", "Untitled")
                        authors=book_loads.get("authors") or []
                        author=authors[0].get("name", "Unknown author") if authors else "Unknown author"
                        get_url= await get_books(url="https://openlibrary.org/search.json", parameters={"q": title, "limit": 1})
                        check_finish=ft.Checkbox(label="Book Finished?", label_position=ft.LabelPosition.LEFT, value=False, on_change=lambda e, book_id=id_book: Book_Finish(e, id_book))
                        docs=get_url.get("docs", [])
                        try:
                            book_url=f"https://openlibrary.org{docs[0]['key']}" if docs else None
                        except Exception:
                            book_url=""
                        try:
                            image=book_loads["image"]
                        except:
                            image="no-image-symbol-missing-available-icon-gallery-vector-45703245-65473930.jpg"
                        
                        if book_url:
                            title_text=ft.Text(title, on_tap=lambda e, url=book_url: launch_url(e, url), color=ft.Colors.BLUE, selectable=True, style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE), tooltip=ft.Tooltip(message=book_url))
                        else:
                            title_text=ft.Text(title, selectable=True)
                        button_delete=ft.FilledButton(content="Delete", icon=ft.Icons.DELETE)
                        info=await asyncio.to_thread(client.table("Saved Books").select("finished").eq("user_name", email).eq("book_name", id_book).execute)
                        if info:
                            check_finish.value=info.data[0].get("finished", False)
                        print(id_book, title, authors)  
                        container_book=ft.Container(
                                content=ft.Column(controls=[
                                            button_delete,
                                            ft.Row(controls=[check_finish], alignment=ft.MainAxisAlignment.CENTER),
                                            ft.Image(src=image, width=125, height=125, border_radius=ft.BorderRadius.all(20)),
                                            ft.Text(id_book, selectable=True),
                                            title_text,
                                            ft.Text(f"Made by {author}", selectable=True)
                                                            
                                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)
                                , data=id_book)
                        view_book.controls.append(
                            container_book
                        )
                        button_delete.on_click=lambda e, book_id=id_book, container=container_book, grid=view_book, email_get=email: Remove_Book(book_id, container, grid, email_get)
                        page.update()

        except Exception as exception:
            print(exception, "2")

    asyncio.create_task(User_Load())

    
    view_book=ft.GridView(
        controls=[
                                        
            ],
            scroll=ft.ScrollMode.AUTO,
            runs_count=4,
            run_spacing=10,
            spacing=10,
            child_aspect_ratio=0.65,
            max_extent=340,
            padding=10,
            expand=True
    )

    library_show=ft.SafeArea(
        content=ft.ResponsiveRow(
            controls=[
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda: ft.context.page.navigate("/home"))
                        ]
                    )
                , col={
                    ft.ResponsiveRowBreakpoint.SM: 12,
                    ft.ResponsiveRowBreakpoint.MD: 3
                }),
                ft.Container(
                    content=ft.Column(
                        controls=[
                            ft.Row(controls=[ft.SearchBar(bar_hint_text="Search...", bar_leading=ft.IconButton(icon=ft.Icons.SEARCH, on_click=None, tooltip=ft.Tooltip(message="Search")), on_submit=None, expand=True)], alignment=ft.MainAxisAlignment.CENTER),
                            view_book
                        ]
                    )
                , col={
                    ft.ResponsiveRowBreakpoint.SM: 12,
                    ft.ResponsiveRowBreakpoint.MD: 9
                })
            ]
        )
    )

    return library_show


def Home(page, user_info):

    secure_storage=fss.SecureStorage()

    client=client_create(page)

    async def Load_User():
        global logged_in
        global email
        try:
            access_key=await secure_storage.get(ACCESS_KEY)
            refresh_key=await secure_storage.get(REFRESH_KEY)
        except Exception as exception:
            access_key=None
            refresh_key=None
            print(exception)    
    
        if not access_key or not refresh_key:
            info=await asyncio.to_thread(client.auth.sign_in_with_password, {"email": user_info["user_name"], "password": user_info["password"]})
            if info:
                email=info.user.email
                login_button.content=ft.Text(f"Welcome, {email}", weight=ft.FontWeight.BOLD)
                page.update()
            return
    
        try:
            info = await asyncio.to_thread(client.auth.set_session, access_key, refresh_key)
            if info:
                logged_in=True
                email=info.user.email
                login_button.content=ft.Text(f"Welcome, {email}", weight=ft.FontWeight.BOLD)
                user_info["access_key"]=access_key
                user_info["refresh_key"]=refresh_key
                page.update()
    
        except Exception as exception:
            print(exception)

    async def launch_url(e, url):
        await ft.UrlLauncher().launch_url(url=url)


    def Router_Container():


        async def Save_Book(book_name, email):
            try:
                info=await asyncio.to_thread(client.table("Saved Books").upsert, {"user_name": email, "book_name": book_name})
                info.neq("user_name", email).neq("book_name", book_name).execute() if email else None
            except Exception as exception:
                print(exception)

        async def Search_Book(email):

            


            container.content.controls[1].controls.clear()

            book_name=search_bar.value.replace(" ", "+")


            try:
                book= await get_books(url="https://api.bigbookapi.com/search-books", parameters={"api-key": os.getenv("API_KEY") if os.getenv("API_KEY") else API_KEY, "query": book_name})        
                
                for book_list in book.get("books", []):
                    for books in book_list:
                        id_book=books.get("id", "Unindentified")
                        title=books.get("title", "Untitled")
                        authors=books.get("authors") or []
                        author=authors[0].get("name", "Unknown author") if authors else "Unknown author"
                        get_url= await get_books(url="https://openlibrary.org/search.json", parameters={"q": title, "limit": 1})
                        docs=get_url.get("docs", [])
                        try:
                            book_url=f"https://openlibrary.org{docs[0]['key']}" if docs else None
                        except Exception:
                            book_url=""
                        try:
                            image=books["image"]
                        except:
                            image="no-image-symbol-missing-available-icon-gallery-vector-45703245-65473930.jpg"

                        if book_url:
                            title_text=ft.Text(title, on_tap=lambda e, url=book_url: launch_url(e, url), color=ft.Colors.BLUE, selectable=True, style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE), tooltip=ft.Tooltip(message=book_url))
                        else:
                            title_text=ft.Text(title, selectable=True)
                    
                        container_book=ft.Container(
                            content=ft.Column(controls=[
                                    ft.FilledButton(content="Save", icon=ft.Icons.SAVE_ALT, on_click=lambda e, saved_book=id_book: Save_Book(saved_book, email)),
                                    ft.Image(src=image, width=125, height=125, border_radius=ft.BorderRadius.all(20)),
                                    ft.Text(id_book, selectable=True),
                                    title_text,
                                    ft.Text(f"Made by {author}", selectable=True)
                                    
                            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)
                        )
            
                        container.content.controls[1].controls.append(container_book)
                        page.update()
            except Exception as exception:
                print("Failed, Please Try Again.",  exception)

        search_bar=ft.SearchBar(bar_hint_text="Search...", autofocus=True, bar_leading=ft.IconButton(icon=ft.Icons.SEARCH, on_click=lambda: Search_Book(email), tooltip=ft.Tooltip(message="Search")), margin=ft.Margin.all(10), on_submit=lambda: Search_Book(email), expand=True)


        container=ft.Container(content=ft.Column(
                    controls=[
                        ft.Row(controls=[search_bar], alignment=ft.MainAxisAlignment.CENTER),
                        ft.GridView(
                            controls=[],
                            scroll=ft.ScrollMode.AUTO,
                            on_scroll=Resize_View,
                            runs_count=4,
                            run_spacing=10, 
                            spacing=10,
                            child_aspect_ratio=0.65,
                            max_extent=340,
                            padding=10,
                            expand=True
                        )
                    ]
                ), col={
                    ft.ResponsiveRowBreakpoint.MD: 12,
                    ft.ResponsiveRowBreakpoint.LG: 9
                })
        
        return container

    def Select_View(event: ft.Event[ft.Container]):
        pass


    def Color_Change(event: ft.Event[ft.Container]):
        if event.data:
            event.control.bgcolor=ft.Colors.PURPLE_ACCENT_100
        else:
            event.control.bgcolor=ft.ColorScheme.primary

    def Theme_Mode(event: ft.Event[ft.Container]):
        if event.control.content.controls[1].value=="Light Mode":
            page.theme_mode=ft.ThemeMode.LIGHT
            event.control.content.controls[1].value="Dark Mode"
            event.control.content.controls[0].icon=ft.Icons.DARK_MODE
        else:
            page.theme_mode=ft.ThemeMode.DARK
            event.control.content.controls[1].value="Light Mode"
            event.control.content.controls[0].icon=ft.Icons.LIGHT_MODE

    def Resize_View(event: ft.Event[ft.PageResizeEvent]):
        home_show.content.height=page.height
        home_show.content.controls[0].height=page.height-25

    asyncio.create_task(Load_User())

    theme_button=ft.Container(
        content=ft.Row(
            controls=[
                ft.Icon(icon=ft.Icons.LIGHT_MODE),
                ft.Text("Light Mode")
            ]
        ),
        padding=ft.Padding.all(10),
        border_radius=ft.BorderRadius.all(20),
        animate=ft.Animation(curve=ft.AnimationCurve.EASE_IN, duration=250),
        data=False,
        on_hover=Color_Change,
        on_click=Theme_Mode
    )

    login_button=ft.Container(content=ft.OutlinedButton(content=ft.Text("Login"), on_click=lambda: ft.context.page.navigate("/login"), width=page.width), margin=ft.Margin.all(10))

    home_show=ft.SafeArea(
        content=ft.ResponsiveRow(
            controls=[
                ft.Container(content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.CircleAvatar(foreground_image_src="illustrative-art-inspiring-logos-book-lovers_1036975-145986-1733507506.jpg", radius=0, width=100, height=115),
                                ft.Column(
                                    controls=[
                                        ft.Text("Fly Book", weight=ft.FontWeight.BOLD),
                                        ft.Text("Discover and Save")
                                    ]
                                )
                            ]
                        ),
                        ft.Container(content=ft.Row(controls=[
                            ft.Icon(icon=ft.Icons.SAVED_SEARCH),
                            ft.Text("Discover")
                        ]), margin=ft.Margin(bottom=15), padding=ft.Padding.all(10), border_radius=ft.BorderRadius.all(20), data=False, animate=ft.Animation(curve=ft.AnimationCurve.EASE_IN, duration=250), on_hover=Color_Change, on_click=Select_View),
                        ft.Container(content=ft.Row(
                            controls=[
                                ft.Icon(icon=ft.Icons.BOOK),
                                ft.Text("My library")
                            ]
                        ), margin=ft.Margin(bottom=15), padding=ft.Padding.all(10), border_radius=ft.BorderRadius.all(20), animate=ft.Animation(curve=ft.AnimationCurve.EASE_IN, duration=250), on_click=lambda: ft.context.page.navigate("/home/library"), on_hover=Color_Change),
                        ft.Container(content=ft.Row(
                            controls=[
                                ft.Icon(icon=ft.Icons.SHOW_CHART),
                                ft.Text("Statistics")
                            ]
                        ), margin=ft.Margin(bottom=15), padding=ft.Padding.all(10), border_radius=ft.BorderRadius.all(20), animate=ft.Animation(curve=ft.AnimationCurve.EASE_IN, duration=250), on_click=lambda: ft.context.page.navigate("/home/statistics"), on_hover=Color_Change),
                        ft.Container(content=ft.Row(
                            controls=[
                                ft.Icon(icon=ft.Icons.SETTINGS),
                                ft.Text("Settings")
                            ]
                            ), padding=ft.Padding.all(10), border_radius=ft.BorderRadius.all(20), animate=ft.Animation(curve=ft.AnimationCurve.EASE_IN, duration=250), on_click=lambda: ft.context.page.navigate("/home/settings"), on_hover=Color_Change),
                        login_button,
                        ft.Container(expand=True),
                        ft.Column(controls=[
                            ft.Column(
                                controls=[
                                    ft.Divider(expand=True),
                                    theme_button
                                ]
                            )
                        ], alignment=ft.MainAxisAlignment.END)

                    ],
                ), border=ft.Border(right=ft.BorderSide(5)), height=page.height-25, col={
                    ft.ResponsiveRowBreakpoint.MD: 12,
                    ft.ResponsiveRowBreakpoint.LG: 3
                }),
                Router_Container()
            ],
            height=page.height-25,
            scroll=ft.ScrollMode.AUTO
            
        )
    )

    page.on_resize=Resize_View
    
    return home_show

def Login(page, user_info):
    secure_storage=fss.SecureStorage()

    client=client_create(page)


    async def Login_Remember():
        user_value=user_field.value
        password_value=password_field.value
        progress.value=None
        progress.update()


        try:

            info= await asyncio.to_thread(client.auth.sign_in_with_password, {
                "email": user_value,
                "password": password_value
            })
            session=info.session
            if info:
                await secure_storage.set(ACCESS_KEY, session.access_token)
                await secure_storage.set(REFRESH_KEY, session.refresh_token)
                progress.value=0
                progress.update()
                user_info["access_key"]=session.access_token
                user_info["refresh_key"]=session.refresh_token
                ft.context.page.navigate("/home")
            else:
                await secure_storage.remove(ACCESS_KEY)
                await secure_storage.remove(REFRESH_KEY)

        except supabase.AuthApiError as error:
            message=str(error).lower()

            if "invalid login credentials" in message:
                user_error.value="Invalid email or password"
                password_error.value="Invalid email or password"
            elif getattr(message, "status", None)==429:
                user_error.value="Too many requests, please try again."
                password_error.value="Too many requests, please try again."
            else:
                user_error.value="Couldn't login, please try again."
                password_error.value="Couldn't login, please try again."
            progress.value=0
            progress.update()
            page.update()

        except Exception as exception:
            progress.value=0
            progress.update()
            print(str(exception))
            



    async def Login_Forget():
        global user_value
        user_value=user_field.value
        global password_value
        password_value=password_field.value

        progress.value=None
        progress.update()

        try:

            info=await asyncio.to_thread(client.auth.sign_in_with_password, 
            {"email": user_value, 
            "password": password_value
            })
            
            if info:
                progress.value=0
                progress.update()
                global logged_in
                logged_in=True
                user_info["user_name"]=user_value
                user_info["password"]=password_value
                ft.context.page.navigate("/home")

        except supabase.AuthApiError as error:
            message=str(error).lower()
            if "invalid login credentials" in message:
                user_error.value="Invalid email or password"
                password_error.value="Invalid email or password"
            elif getattr(error, "status", None)==429:
                user_error.value="Too many requests, please try again."
                password_error.value="Too many requests, please try again."
            else:
                user_error.value="Couldn't login, please try again."
                password_error.value="Couldn't login, please try again."
            page.update()
            progress.value=0
            progress.update()



        except Exception as exception:
            progress.value=0
            progress.update()
            print(str(exception))


    async def Load_User():
        global logged_in
        access_key=await secure_storage.get(ACCESS_KEY)
        refresh_key=await secure_storage.get(REFRESH_KEY)      

        if not access_key or not refresh_key:
            info=await asyncio.to_thread(client.auth.sign_in_with_password, {"email": user_info["user_name"], "password": user_info["password"]})
            if info.user:
                logged_in=True
                ft.context.page.navigate("/home")
            return

        try:
            info=client.auth.set_session(access_key, refresh_key)
            if info:
                logged_in=True
                ft.context.page.navigate("/home")

        except Exception as exception:
            print(exception)


    def Check_Login():
        if remember_check.value:
            asyncio.create_task(Login_Remember())
        else:
            asyncio.create_task(Login_Forget())

    def Resize_View():
        login_show.content.height=page.height
        login_button.width=page.width
    
    def Enter_Submit(key: ft.KeyboardEvent):
        if key.key=="Enter":
            Check_Login()
    
    page.on_resize=Resize_View

    page.on_keyboard_event=Enter_Submit

    asyncio.create_task(Load_User())

    login_button=ft.FilledButton(content="Login", bgcolor=ft.Colors.BLUE_900, width=page.width, on_click=Check_Login)
    remember_check=ft.Checkbox(label="Remember Me", label_style=ft.TextStyle(color=ft.Colors.BLACK))
    user_field=ft.TextField(color=ft.Colors.BLACK, autofocus=True, border=ft.OutlineInputBorder(border_radius=ft.BorderRadius.all(20)), expand=True)
    user_error = ft.Text("", margin=ft.Margin(bottom=10), color=ft.Colors.RED)
    password_field=ft.TextField(color=ft.Colors.BLACK, password=True, can_reveal_password=True, border=ft.OutlineInputBorder(border_radius=ft.BorderRadius.all(20)), expand=True)
    password_error=ft.Text("", margin=ft.Margin(bottom=10), color=ft.Colors.RED)
    progress=ft.ProgressRing(value=0)

    login_show=ft.SafeArea(
        content=ft.Container(
            alignment=ft.Alignment.CENTER,
            expand=True,
            height=page.height,
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                expand=True,
                controls=[
                    ft.ResponsiveRow(controls=[ft.Container(
                        content=ft.Column(
                            controls=[
                               ft.Text("Username or Email", color=ft.Colors.BLACK),
                               user_field,
                               user_error,
                               ft.Text("Password", color=ft.Colors.BLACK),
                               password_field,
                               password_error,
                               ft.Row(controls=[
                                   remember_check,
                               ], expand=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                               login_button,
                                ft.Row(controls=[
                                    ft.GestureDetector(content=ft.Text("Not a member yet? Register now.", color=ft.Colors.BLUE, style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE)), mouse_cursor=ft.MouseCursor.CLICK, on_tap=lambda: ft.context.page.navigate("/sign_up"))
                                ], alignment=ft.MainAxisAlignment.CENTER, margin=ft.Margin.all(10)),
                                ft.Row(controls=[progress], alignment=ft.MainAxisAlignment.CENTER)
                            ]
                        , margin=ft.Margin.all(10))
                    , bgcolor=ft.Colors.WHITE, border_radius=ft.BorderRadius.all(20), padding=ft.Padding(top=50, bottom=50))], width=500)
                ]
            )
        )
    , expand=True)
    return login_show


def Home_Settings(page, user_info, navigation_view, navigation_ring, vertical_divide, main_content):

    row_settings=ft.Row(
        controls=[
            navigation_ring if page.width>=992 else None,
            vertical_divide if page.width>=992 else None,
            main_content
        ]
    , height=page.height)


    settings_show=ft.SafeArea(
        content=ft.SafeArea(
            content=row_settings
        )
    )

    return settings_show

def Register(page):

    client=client_create(page)

    async def Register_Normal():
        user_value=user_field.value
        password_value=password_field.value

        progress.value=None
        progress.update()

        try:

            info = await asyncio.to_thread(client.auth.sign_up, 
            {"email": user_value, 
                "password": password_value})
            if info:
                progress.value=0
                progress.update()
                ft.context.page.navigate("/email_confirm")
        except Exception as exception:
            progress.value=0
            progress.update()
            print(exception)

    def Enter_Register(key: ft.KeyboardEvent):
        if key.key=="Enter":
            Register_Normal()

        
    

    def Resize_View():
        show_register.content.height=page.height
        register_button.width=page.width



    page.on_resize=Resize_View
    page.on_keyboard_event=Enter_Register

    register_button=ft.FilledButton(content="Register", bgcolor=ft.Colors.BLUE_900, width=page.width, on_click=Register_Normal)
    user_field=ft.TextField(color=ft.Colors.BLACK, autofocus=True, border=ft.OutlineInputBorder(border_radius=ft.BorderRadius.all(20)), expand=True, margin=ft.Margin(bottom=25))
    password_field=ft.TextField(color=ft.Colors.BLACK, password=True, can_reveal_password=True, border=ft.OutlineInputBorder(border_radius=ft.BorderRadius.all(20)), expand=True, margin=ft.Margin(bottom=25))
    progress=ft.ProgressRing(value=0)

    show_register=ft.SafeArea(
        content=ft.Container(
            content=ft.Column(
                controls=[
                    ft.ResponsiveRow(
                        controls=[
                            ft.Container(
                                content=ft.Column(
                                    controls=[
                                        ft.Text("Username or Email", color=ft.Colors.BLACK),
                                        user_field,
                                        ft.Text("Password", color=ft.Colors.BLACK),
                                        password_field,
                                        register_button,
                                        ft.Row(
                                            controls=[ft.GestureDetector(content=ft.Text("Already a Member?, Login", color=ft.Colors.BLUE, style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE)), mouse_cursor=ft.MouseCursor.CLICK, on_tap=lambda: ft.context.page.navigate("/login"))]
                                            , alignment=ft.MainAxisAlignment.CENTER),
                                        ft.Row(
                                            controls=[progress], alignment=ft.MainAxisAlignment.CENTER
                                        )

                                    ]
                                , margin=ft.Margin.all(10))
                            , bgcolor=ft.Colors.WHITE, border_radius=ft.BorderRadius.all(20), padding=ft.Padding(top=50, bottom=50))
                        ],
                        width=500
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                expand=True
            ),
            alignment=ft.Alignment.CENTER,
            expand=True,
            height=page.height,

        )
    , expand=True)
    return show_register

def Confirm_Email(page):
    show_confirm=ft.SafeArea(
        content=ft.Container(
            content=ft.Column(
                controls=[
                    ft.ResponsiveRow(
                        controls=[
                            ft.Container(
                                content=ft.Column(
                                    controls=[
                                        ft.Text("Please Confirm your Email.", color=ft.Colors.BLACK, size=26),
                                        ft.GestureDetector(content=ft.Text("Go to login page", style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE), color=ft.Colors.BLACK), mouse_cursor=ft.MouseCursor.CLICK, on_tap=lambda: ft.context.page.navigate("/login"))
                                    ]
                                , horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER),
                                bgcolor=ft.Colors.WHITE, border_radius=ft.BorderRadius.all(20), padding=ft.Padding(top=50, bottom=50)
                            )
                        ],
                        width=500
                    )
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                expand=True
            ), 
            alignment=ft.Alignment.CENTER,
            expand=True,
            height=page.height
        )
    , expand=True)
    return show_confirm

def Main(page: ft.Page):
    page.title="Fly Book"
    page.adaptive=True

    client=client_create(page)

    progress_ring=ft.ProgressRing()

    page.add(progress_ring)

    secure_storage=fss.SecureStorage()

    user_info={"user_name": None, "password": None, "access_key": None, "refresh_key": None}

    async def Launch_Github():
        try:
            url_launcher=ft.UrlLauncher()
            await url_launcher.launch_url("https://github.com/Soullover123")
        except Exception as exception:
            print(exception)

    

    current_theme=None

    def Theme_Select(event: ft.Event[ft.Dropdown]):
        event.control.color=event.control.value
        page.theme=ft.Theme(color_scheme_seed=event.control.value, button_theme=ft.ButtonTheme(style=ft.ButtonStyle(bgcolor=event.control.value)), checkbox_theme=ft.CheckboxTheme(overlay_color=event.control.value), color_scheme=ft.ColorScheme(primary=event.control.value))
        nonlocal current_theme
        current_theme=event.control.value



    async def Load_User():
        page.remove(progress_ring)
        access_key=await secure_storage.get(ACCESS_KEY)
        refresh_key=await secure_storage.get(REFRESH_KEY)
        if not access_key or not refresh_key:
            info_email=await asyncio.to_thread(client.auth.sign_in_with_password, {"email": user_info["email"], "password": user_info["password"]})
            if info_email:
                user_prefrences=await asyncio.to_thread(client.table("User Prefrences").select("*").eq("user_name", client.auth.get_user().user.email).execute)
                if user_prefrences.data[0]:
                    page.theme=ft.Theme(color_scheme_seed=user_prefrences.data[0].get("Theme_Color"), button_theme=ft.ButtonTheme(style=ft.ButtonStyle(bgcolor=user_prefrences.data[0].get("Theme_Color"))), checkbox_theme=ft.CheckboxTheme(overlay_color=user_prefrences.data[0].get("Theme_Color")), color_scheme=ft.ColorScheme(primary=user_prefrences.data[0].get("Theme_Color")))
                    page.update()
            return
        
        info=await asyncio.to_thread(client.auth.set_session, access_token=access_key, refresh_token=refresh_key)
        if info:
            user_prefrences=await asyncio.to_thread(client.table("User Prefrences").select("*").eq("user_name", client.auth.get_user().user.email).execute)
            if user_prefrences.data[0]:
                page.theme=ft.Theme(color_scheme_seed=user_prefrences.data[0].get("Theme_Color"), button_theme=ft.ButtonTheme(style=ft.ButtonStyle(bgcolor=user_prefrences.data[0].get("Theme_Color"))), checkbox_theme=ft.CheckboxTheme(overlay_color=user_prefrences.data[0].get("Theme_Color")), color_scheme=ft.ColorScheme(primary=user_prefrences.data[0].get("Theme_Color")))
                page.update()
                

    asyncio.create_task(Load_User())


    async def Change_Password():
        info=await client.auth.reset_password_email(client.auth.get_user().user.email, options={
            "redirectTo": ""
        })
    async def Logout_Account():
        await secure_storage.remove(ACCESS_KEY)
        await secure_storage.remove(REFRESH_KEY)
        await asyncio.to_thread(client.auth.sign_out)
        ft.context.page.navigate("/home")
        

        

    def set_content(index):


        async def Save_Changes():
            info=await asyncio.to_thread(client.table("User Prefrences").select("user_name").eq("user_name", client.auth.get_user().user.email).execute)
            if info.data:
                await asyncio.to_thread(client.table("User Prefrences").update({"Theme_Color": theme_dropdown.value}).eq("user_name", client.auth.get_user().user.email).execute)
            else:
                await asyncio.to_thread(client.table("User Prefrences").insert({"user_name": client.auth.get_user().user.email, "Theme_Color": theme_dropdown.value}).execute)

        user_field=ft.TextField(expand=True)
        password_field=ft.TextField(password=True, can_reveal_password=True, expand=True)

        theme_dropdown=ft.Dropdown(value="blue", on_select=Theme_Select, options=[
            ft.DropdownOption(key="blue", content=ft.Text("Blue", color=ft.Colors.BLUE)),
            ft.DropdownOption(key="red", content=ft.Text("Red", color=ft.Colors.RED)),
            ft.DropdownOption(key="green", content=ft.Text("Green", color=ft.Colors.GREEN)),
            ft.DropdownOption(key="purple", content=ft.Text("Purple", color=ft.Colors.PURPLE)),
            ft.DropdownOption(key="amber", content=ft.Text("Amber", color=ft.Colors.AMBER)),
            ft.DropdownOption(key="pink", content=ft.Text("Pink", color=ft.Colors.PINK)),
            ft.DropdownOption(key="cyan", content=ft.Text("Cyan", color=ft.Colors.CYAN))
        ])


        if index==0:
            main_content.controls=[
                ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda: ft.context.page.navigate("/home")),
                ft.Row(controls=[
                    ft.Text("Change Theme"),
                    theme_dropdown
                ]),
                ft.OutlinedButton(content=ft.Text("Save Changes"), on_click=Save_Changes)
            ]
            page.update()
        elif index==1:
            main_content.controls=[
                ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda: ft.context.page.navigate("/home")),
                ft.Row(controls=[
                    ft.Text("Change Your Password: ", width=175),
                    password_field
                ], height=50),
                ft.OutlinedButton(content=ft.Text("Change Password"), on_click=Change_Password),
                ft.FilledButton(content=ft.Text("Logout", color=ft.Colors.WHITE), bgcolor=ft.Colors.RED, on_click=Logout_Account),
            ]
            page.update()
        elif index==2:
            main_content.controls=[
                ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda: ft.context.page.navigate("/home")),
                ft.Container(
                content=ft.Column(controls=[
                ft.Text("Made my Ayman."),
                ft.Text("Visit me On github.", color=ft.Colors.BLUE, style=ft.TextStyle(decoration=ft.TextDecoration.UNDERLINE, decoration_color=ft.Colors.BLUE), on_tap=Launch_Github, selectable=True)], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True
                ), alignment=ft.Alignment.CENTER, expand=True)
            ]
            page.update()
    def Change_Bar(event: ft.Event[ft.NavigationBar]):
        navigation_ring.selected_index=event.control.selected_index
        set_content(event.control.selected_index)

    def Change_Rail(event: ft.Event[ft.NavigationBar]):
        set_content(event.control.selected_index)
        navigation_bar.selected_index=event.control.selected_index


    navigation_bar=ft.NavigationBar(
        selected_index=0,
        on_change=Change_Bar,
        destinations=[
            ft.NavigationBarDestination(
                label="App Settings",
                icon=ft.Icons.SETTINGS_APPLICATIONS
            ),
            ft.NavigationBarDestination(
                label="Account Settings",
                icon=ft.Icons.PERSON
            ),
            ft.NavigationBarDestination(
                label="About",
                icon=ft.Icons.INFO
            )
        ]
    )

    navigation_ring=ft.NavigationRail(
        selected_index=0,
        height=page.height,
        on_change=Change_Rail,
        destinations=[
            ft.NavigationRailDestination(
                label=ft.Text("App Settings"),
                icon=ft.Icons.SETTINGS_APPLICATIONS
            ),
            ft.NavigationRailDestination(
                label=ft.Text("Account Settings"),
                icon=ft.Icons.PERSON

            ),
            ft.NavigationRailDestination(
                label=ft.Text("About"),
                icon=ft.Icons.INFO
            )
        ]
    )
    main_content=ft.Column(
        controls=[

        ],
        expand=True
    )

    vertical_divide=ft.VerticalDivider(width=1, thickness=1)

    set_content(0)


    def Route():  
        page.views.clear()

        if page.route=="/home":
            home_page=Home(page, user_info)
            active_view=home_page
            page.views.append(
                ft.View(
                    route="/home",
                    controls=[
                        home_page
                    ]
                )
            )
        elif page.route=="/login":
            login_page=Login(page, user_info)
            active_view=login_page
            page.views.append(
                ft.View(
                    route="/login",
                    controls=[
                        login_page  
                    ], scroll=ft.ScrollMode.AUTO, bgcolor=ft.Colors.TRANSPARENT, 
                    decoration=ft.BoxDecoration(image=ft.DecorationImage(src="old-book-in-the-red-obnozhka-symbol-of-knowledge-and-learning-photo-3282052120.jpg", fit=ft.BoxFit.COVER, opacity=0.7))
                )
            )
        elif page.route=="/home/settings":
            settings_page=Home_Settings(page, user_info, navigation_bar, navigation_ring, vertical_divide, main_content)
            active_view=settings_page

            def Resize_Navigation(event: ft.PageResizeEvent):
                if event.width<=992:
                    settings_view.navigation_bar=navigation_bar
                    navigation_ring.visible=False
                    vertical_divide.visible=False
                    page.update()
                else:
                    settings_view.navigation_bar=None
                    navigation_ring.visible=True
                    vertical_divide.visible=True
                    page.update()
            page.on_resize=Resize_Navigation
            settings_view=ft.View(
                route="/home/settings",
                controls=[
                    settings_page
                ], scroll=ft.ScrollMode.AUTO, navigation_bar=navigation_bar if page.width < 992 else None
            )
            page.views.append(
                settings_view
            )
        elif page.route=="/sign_up":
            register_page=Register(page)
            active_view=register_page
            page.views.append(
                ft.View(
                    route="/sign_up",
                    controls=[
                        register_page
                    ], scroll=ft.ScrollMode.AUTO, bgcolor=ft.Colors.TRANSPARENT,
                    decoration=ft.BoxDecoration(image=ft.DecorationImage(src="old-book-in-the-red-obnozhka-symbol-of-knowledge-and-learning-photo-3282052120.jpg", fit=ft.BoxFit.COVER, opacity=0.7))
                )
            )
        elif page.route=="/email_confirm":
            page_confirm=Confirm_Email(page)
            active_view=page_confirm
            page.views.append(
                ft.View(
                    route="/email_confirm",
                    controls=[
                        page_confirm
                    ], scroll=ft.ScrollMode.AUTO, bgcolor=ft.Colors.TRANSPARENT,
                    decoration=ft.BoxDecoration(image=ft.DecorationImage(src="old-book-in-the-red-obnozhka-symbol-of-knowledge-and-learning-photo-3282052120.jpg", fit=ft.BoxFit.COVER, opacity=0.7))
                )
            )
        elif page.route=="/home/library":
            page_library=Library(page, user_info)
            page.views.append(
                ft.View(
                    route="/home/library",
                    controls=[
                        page_library
                    ], scroll=ft.ScrollMode.AUTO
                )
            )
        elif page.route=="/home/statistics":
            page_statistics=Statistics(page, user_info)
            page.views.append(
                ft.View(
                    route="/home/statistics",
                    controls=[
                        page_statistics
                    ], scroll=ft.ScrollMode.AUTO
                )
            )



    
    
    page.on_route_change=Route
    page.navigate("/home")


ft.run(Main, assets_dir="assets")
